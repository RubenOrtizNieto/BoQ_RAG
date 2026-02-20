import os
import json
import re
import uuid
import numpy as np
import pdfplumber
from services.openai_extractor import extract_partial_boq, refine_mapping_with_llm
from services.boq_utils import merge_boq_structures, flatten_boq_items
from services.vector_engine import get_embedding, get_embeddings_batch, find_top_k_candidates_hierarchical
from services.feedback_service import FeedbackManager
from models.boq_models import BoQ, MappingReport

OUTPUT_DIR = "boq_extractor_embeddings/outputs/extractions"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Instancia global del feedback
feedback_manager = FeedbackManager()

def process_pdf_in_chunks(pdf_path: str, chunk_size: int = 2, save_path: str = None) -> BoQ:
    """
    Procesa un PDF en chunks y extrae la información de BoQ usando Azure OpenAI.
    
    Args:
        pdf_path: Ruta al archivo PDF
        chunk_size: Número de páginas por chunk
        save_path: Ruta completa para guardar el JSON resultante
    
    Returns:
        BoQ completo extraído del PDF
    """
    full_boq = BoQ(project_name="Extracción Incremental", chapters=[])
    
    print(f"\n[INFO] Procesando PDF: {pdf_path}")
    
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"   Total de páginas: {total_pages}")
        
        for i in range(0, total_pages, chunk_size):
            chunk_text = ""
            
            for j in range(i, min(i + chunk_size, total_pages)):
                page = pdf.pages[j]
                
                # Extraer texto
                text = page.extract_text() or ""
                
                # Extraer tablas
                tables = page.extract_tables()
                table_text = ""
                if tables:
                    for table in tables:
                        for row in table:
                            if row:
                                table_text += " | ".join([str(c) for c in row if c]) + "\n"
                
                chunk_text += f"\n--- Página {j+1} ---\n{text}\n{table_text}"
            
            print(f"   [INFO] Procesando páginas {i+1} a {min(i+chunk_size, total_pages)}...")
            partial_boq = extract_partial_boq(chunk_text)
            
            # PROCESAMIENTO DE VARIANTES (SUFFIXES)
            from services.boq_utils import process_suffix_variants
            partial_boq = process_suffix_variants(partial_boq)
            
            full_boq = merge_boq_structures(full_boq, partial_boq)
    
    # Guardar el BoQ extraído
    if save_path:
        output_file = save_path
    else:
        output_file = os.path.join(OUTPUT_DIR, os.path.basename(pdf_path).replace('.pdf', '.json'))
        
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(full_boq.model_dump_json(indent=2))
    
    print(f"   [SUCCESS] BoQ guardado en: {output_file}")
    
    return full_boq

def align_chapters(boq_v2: BoQ, boq_v3: BoQ):
    """
    Alinea los capítulos de V2 con V3 usando similitud semántica.
    
    Returns:
        Diccionario de mapeo {descripción_v2: descripción_v3}
    """
    print("\n[INFO] Alineando jerarquía de capítulos...")
    chapter_map = {}
    
    # Batch processing for V2 chapters
    v2_descs = [c.description for c in boq_v2.chapters]
    print(f"   Generando embeddings para {len(v2_descs)} capítulos V2...")
    v2_embs = get_embeddings_batch(v2_descs)
    
    # Batch processing for V3 chapters
    v3_descs = [c.description for c in boq_v3.chapters]
    print(f"   Generando embeddings para {len(v3_descs)} capítulos V3...")
    v3_embs = get_embeddings_batch(v3_descs)
    
    for i, c_v2 in enumerate(boq_v2.chapters):
        v2_vec = v2_embs[i]
        best_match = None
        max_sim = -1
        
        for j, c_v3 in enumerate(boq_v3.chapters):
            v3_vec = v3_embs[j]
            
            # Calculo manual de coseno para evitar overhead de numpy en loop pequeño
            dot_product = np.dot(v2_vec, v3_vec)
            norm_v2 = np.linalg.norm(v2_vec)
            norm_v3 = np.linalg.norm(v3_vec)
            
            if norm_v2 == 0 or norm_v3 == 0:
                sim = 0
            else:
                sim = dot_product / (norm_v2 * norm_v3)
            
            if sim > max_sim:
                max_sim = sim
                best_match = c_v3.description
        
        if max_sim > 0.6:
            chapter_map[c_v2.description] = best_match
            print(f"   '{c_v2.description}' → '{best_match}' (similitud: {max_sim:.3f})")
    
    return chapter_map

def run_full_pipeline(v2_path: str, v3_path: str, technology: str = "PV", output_dir: str = None):
    """
    Pipeline completo de extracción, mapeo y generación de reporte.
    
    Args:
        v2_path: Ruta al PDF de la versión Legacy (V2)
        v3_path: Ruta al PDF de la versión Maestra (V3)
        technology: Tecnología del proyecto (PV, WF, SET, HVL) para seleccionar template Excel.
        output_dir: Directorio para guardar resultados (opcional).
    """
    print("\n" + "="*80)
    print(f"[START] INICIANDO PIPELINE DE ANÁLISIS Y COMPARACIÓN DE BOQ ({technology})")
    print("="*80)
    
    # 1. Extracción de V2 (Legacy)
    print("\n[1/5] EXTRACCIÓN DE V2 (LEGACY)")
    v2_json_path = os.path.join(output_dir, "v2_boq.json") if output_dir else None
    boq_v2 = process_pdf_in_chunks(v2_path, save_path=v2_json_path)
    
    # 2. Extracción de V3 (Maestro/Template)
    print("\n[2/5] GESTIÓN DE TEMPLATE V3 (MAESTRO)")
    
    # Rutas base para templates por tecnología
    template_dir = os.path.join("Data", "Templates", technology)
    os.makedirs(template_dir, exist_ok=True)
    
    v3_json_path = os.path.join(template_dir, "v3_master.json")
    v3_pdf_path_tech = os.path.join(template_dir, "v3_template.pdf")
    
    # A. Verificar si ya existe el JSON procesado
    if os.path.exists(v3_json_path):
        print(f"   [CACHE] Template V3 procesado encontrado: {v3_json_path}")
        print("   Cargando directamente sin re-procesar PDF...")
        try:
            with open(v3_json_path, "r", encoding="utf-8") as f:
                boq_v3 = BoQ.model_validate_json(f.read())
            print(f"   [SUCCESS] Template V3 cargado ({len(boq_v3.chapters)} capítulos).")
        except Exception as e:
            print(f"   [ERROR] Corrupción en cache V3: {e}. Se intentará reprocesar.")
            if os.path.exists(v3_json_path):
                os.remove(v3_json_path) # Eliminar corrupto
            boq_v3 = None
    else:
        boq_v3 = None

    # B. Si no existe cache o falló, procesar PDF
    if not boq_v3:
        # Buscar PDF específico de tecnología
        if not os.path.exists(v3_pdf_path_tech):
             # Fallback a ruta genérica si se pasó en argumentos
             if os.path.exists(v3_path):
                 print(f"   [INFO] Usando PDF V3 genérico: {v3_path}")
                 proc_path = v3_path
             else:
                 print(f"[ERROR] No se encuentra PDF de template en {v3_pdf_path_tech} ni en {v3_path}")
                 return None
        else:
             print(f"   [INFO] Usando PDF V3 específico: {v3_pdf_path_tech}")
             proc_path = v3_pdf_path_tech

        boq_v3 = process_pdf_in_chunks(proc_path)
        
        # Guardar en cache para futuro uso
        print(f"   [CACHE] Guardando resultado V3 para futuros usos en: {v3_json_path}")
        with open(v3_json_path, "w", encoding="utf-8") as f:
            f.write(boq_v3.model_dump_json(indent=2))

    # 3. Alineación jerárquica
    print("\n[3/5] ALINEACIÓN JERÁRQUICA")
    chapter_mapping = align_chapters(boq_v2, boq_v3)
    
    # 4. Indexación Vectorial de V3
    print("\n[4/5] INDEXACIÓN VECTORIAL DE V3")
    v3_flat = flatten_boq_items(boq_v3)
    v3_lookup = {item['id']: item for item in v3_flat}
    
    # Batch processing V3 items
    print(f"   Generando embeddings para {len(v3_flat)} ítems V3 (Batch)...")
    v3_texts = [item['text_for_embedding'] for item in v3_flat]
    v3_embs = get_embeddings_batch(v3_texts)
    
    for idx, item in enumerate(v3_flat):
        item['embedding'] = v3_embs[idx]
    
    # 5. Mapeo con Memoria RAG
    print("\n[5/5] MAPEO INTELIGENTE CON FEEDBACK RAG")
    v2_flat = flatten_boq_items(boq_v2)
    final_mappings = []
    
    # Batch processing V2 items for initial embeddings
    print(f"   Generando embeddings para {len(v2_flat)} ítems V2 (Batch)...")
    v2_texts = [item['text_for_embedding'] for item in v2_flat]
    v2_embs = get_embeddings_batch(v2_texts)
    
    print(f"   Procesando mapeo para {len(v2_flat)} ítems...")
    
    for idx, v2_item in enumerate(v2_flat):
        # A. Usar embedding pre-calculado
        v2_vec = v2_embs[idx]
        
        # B. Consultar Memoria de Feedback (Múltiples casos)
        precedents = feedback_manager.find_similar_cases(v2_item['text_for_embedding'], threshold=0.82, top_k=3)
        
        if precedents:
            print(f"   [INFO] {len(precedents)} precedentes encontrados para {v2_item['id']}")
        
        # C. Búsqueda Vectorial Estándar
        candidates = find_top_k_candidates_hierarchical(
            v2_vec,
            v2_item['chapter_desc'],
            v3_flat,
            chapter_mapping,
            k=5
        )
        
        # D. Inyección de Candidatos Históricos
        # Inyectamos todos los precedentes encontrados al principio de la lista
        for prec in reversed(precedents): # Reversed para que el más relevante quede primero
            exists = any(c['id'] == prec.correct_v3_id for c in candidates)
            if not exists and prec.correct_v3_id in v3_lookup:
                target_v3 = v3_lookup[prec.correct_v3_id]
                candidates.insert(0, {
                    "id": target_v3['id'],
                    "desc": target_v3['item_obj'].description,
                    "unit": target_v3['item_obj'].unit,
                    "item_obj": target_v3['item_obj'],  # Objeto completo
                    "score": 0.99,  # Score artificialmente alto por precedente
                    "source": "History"
                })
        
        # E. Refinamiento con IA (con Reglas Globales y Múltiples Precedentes)
        global_rules = feedback_manager.get_applicable_rules(v2_item['text_for_embedding'])
        mapping_result = refine_mapping_with_llm(v2_item, candidates, precedents, global_rules)
        final_mappings.append(mapping_result)
        
        if (idx + 1) % 5 == 0:
            print(f"   Progreso: {idx + 1}/{len(v2_flat)}")

    # Generar reporte final
    report = MappingReport(
        project_title=f"Mapping: {boq_v2.project_name}",
        mappings=final_mappings
    )
    
    # Determine output directory
    output_base = output_dir if output_dir else OUTPUT_DIR
    os.makedirs(output_base, exist_ok=True)
    
    # Main.py expects "mapping_report.json" in the job directory
    report_path = os.path.join(output_base, "mapping_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report.model_dump_json(indent=2))
    
    # 6. Generación de Excel Relleno (Template V3 Dinámico)
    # Buscar template Excel en la carpeta de la tecnología
    # template_dir ya fue definido arriba: Data/Templates/{technology}
    
    template_name = "v3_template.xlsx" # Nombre estandar dentro de la carpeta tech
    v3_excel_template = os.path.join(template_dir, template_name)
    
    # Fallback si no existe específico, buscar en standard global (legacy)
    if not os.path.exists(v3_excel_template):
        print(f"[WARN] Plantilla Excel no encontrada en '{v3_excel_template}'. Buscando genérica en Data/Standard/v3_template.xlsx.")
        v3_excel_template = "Data/Standard/v3_template.xlsx"

    filled_output = os.path.join(output_base, f"v3_filled_boq_{technology}_{uuid.uuid4().hex[:6]}.xlsx")
    
    if os.path.exists(v3_excel_template):
        print(f"\n[6/6] RELLENO DE PLANTILLA V3 ({os.path.basename(v3_excel_template)})")
        from services.template_filler import TemplateFiller
        
        try:
            filler = TemplateFiller(v3_excel_template)
            filler.load_template()
            filler.fill_and_save(report.mappings, filled_output)
            print(f"   [SUCCESS] Excel generado: {filled_output}")
            return filled_output # Retornar ruta para la API
        except Exception as e:
            print(f"[ERROR] Error al rellenar plantilla: {e}")
            return None
    else:
        print(f"\n[WARN] No se encontró plantilla Excel V3 en: {v3_excel_template}")
        print("   Saltando paso de relleno de plantilla.")
        return None

    # Estadísticas
    total_items = len(final_mappings)
    with_historical = sum(1 for m in final_mappings if m.historical_match_used)
    
    print("\n" + "="*80)
    print("[SUCCESS] PIPELINE COMPLETADO")
    print("="*80)
    print(f"   [INFO] Ítems procesados: {total_items}")
    print(f"   [INFO] Matches históricos usados: {with_historical}")
    print(f"   [INFO] Reporte JSON: {report_path}")
    if os.path.exists(filled_output):
        print(f"   [INFO] Excel Relleno: {filled_output}")
    print("="*80 + "\n")

if __name__ == "__main__":
    # Rutas por defecto
    v2_pdf = "Data/Legacy/v2.pdf"
    v3_pdf = "Data/Standard/v3.pdf"
    
    # Verificar que existen los archivos
    if not os.path.exists(v2_pdf):
        print(f"[WARN] No se encuentra el archivo V2: {v2_pdf}")
        print("   Coloca tu PDF legacy en Data/Legacy/v2.pdf")
    
    if not os.path.exists(v3_pdf):
        print(f"[WARN] No se encuentra el archivo V3: {v3_pdf}")
        print("   Coloca tu PDF template en Data/Standard/v3.pdf")
    
    if os.path.exists(v2_pdf) and os.path.exists(v3_pdf):
        run_full_pipeline(v2_pdf, v3_pdf)
    else:
        print("\n[INFO] Para ejecutar el pipeline, asegúrate de tener ambos archivos PDF.")
