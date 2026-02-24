import os
import json
import re
import uuid
import numpy as np
import pdfplumber
from services.openai_extractor import extract_partial_boq, refine_mapping_with_llm, extract_boq_from_visual_json
from services.boq_utils import merge_boq_structures, flatten_boq_items
from services.vector_engine import get_embedding, get_embeddings_batch, find_top_k_candidates_hierarchical, tokenize_for_bm25
from services.feedback_service import FeedbackManager
from services.excel_visual_parser import ExcelVisualParser
from models.boq_models import BoQ, MappingReport
from rank_bm25 import BM25Plus

OUTPUT_DIR = "boq_extractor_embeddings/outputs/extractions"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Instancia global del feedback
feedback_manager = FeedbackManager()

def process_pdf_in_chunks(pdf_path: str, chunk_size: int = 150, overlap: int = 30, save_path: str = None) -> BoQ:
    """
    Procesa un PDF extrayendo todo el texto y dividiéndolo en fragmentos (líneas) con solapamiento,
    manteniendo el contexto entre fragmentos.
    
    Args:
        pdf_path: Ruta al archivo PDF
        chunk_size: Número de líneas de texto por chunk
        overlap: Número de líneas a solapar entre chunks
        save_path: Ruta completa para guardar el JSON resultante
    
    Returns:
        BoQ completo extraído del PDF
    """
    full_boq = BoQ(project_name="Extracción Incremental", chapters=[])
    
    print(f"\n[INFO] Procesando PDF por líneas (Chunk Size: {chunk_size}, Overlap: {overlap}): {pdf_path}")
    
    all_text_lines = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            print(f"   [INFO] Extrayendo texto de {total_pages} páginas...")
            
            for page in pdf.pages:
                # Extraer texto principal
                text = page.extract_text()
                if text:
                    all_text_lines.extend(text.splitlines())
                
                # Extraer tablas adicionales no capturadas bien por extract_text
                tables = page.extract_tables()
                if tables:
                    for table in tables:
                        for row in table:
                            if row:
                                # Filtrar posibles Nones en celdas
                                cols = [str(c).replace('\n', ' ') for c in row if c is not None]
                                if cols:
                                    all_text_lines.append(" | ".join(cols))
    except Exception as e:
        print(f"   [ERROR CRITICO] Fallo al abrir o leer el PDF con pdfplumber: {e}")
        raise
        
    total_lines = len(all_text_lines)
    print(f"   [INFO] Texto total extraído: {total_lines} líneas.")
    
    if total_lines == 0:
        print("   [WARN] El PDF parece estar vacío o es una imagen sin texto OCR.")
        return full_boq

    # Limpieza básica de líneas vacías extremas para optimizar tokens
    lines = [line.strip() for line in all_text_lines if line.strip()]
    total_lines = len(lines)
    print(f"   [INFO] Líneas útiles tras limpieza: {total_lines}.")

    # Estado de contexto continuo
    last_chapter = None
    last_subchapter = None
    
    i = 0
    chunk_idx = 1
    
    while i < total_lines:
        end = min(i + chunk_size, total_lines)
        chunk_lines = lines[i:end]
        chunk_text = "\n".join(chunk_lines)
        
        print(f"   [INFO] Bloque {chunk_idx}: Líneas {i} a {end} (Enviando al LLM...)")
        
        partial_boq = extract_partial_boq(
            chunk_text,
            previous_chapter=last_chapter,
            previous_subchapter=last_subchapter
        )
        
        # PROCESAMIENTO DE VARIANTES (SUFFIXES)
        from services.boq_utils import process_suffix_variants
        partial_boq = process_suffix_variants(partial_boq)
        
        # Actualizar memoria de contexto
        if partial_boq.chapters:
            last_chapter = partial_boq.chapters[-1].description
            if partial_boq.chapters[-1].subchapters:
                last_subchapter = partial_boq.chapters[-1].subchapters[-1].description
            else:
                last_subchapter = None
                
        full_boq = merge_boq_structures(full_boq, partial_boq)
        
        if end >= total_lines:
            break
            
        i += (chunk_size - overlap)
        chunk_idx += 1
    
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

def process_excel_in_chunks(excel_path: str, chunk_size: int = 40, save_path: str = None) -> BoQ:
    """
    Procesa un archivo Excel aprovechando su metadata visual para evitar la pérdida
    de jerarquía mediante conversión a PDF.
    
    1. Usa ExcelVisualParser para obtener filas con marcas de estilo (negrita, sangría)
    2. Divide las filas en bloques lógicos.
    3. Envía el JSON de cada bloque a `extract_boq_from_visual_json`.
    4. Ensambla y devuelve un único modelo BoQ.
    """
    print(f"\n[INFO] Procesando Excel por filas visuales (Chunk: {chunk_size}): {excel_path}")
    full_boq = BoQ(chapters=[])
    
    try:
        parser = ExcelVisualParser(excel_path)
        sheet_names = parser.get_sheet_names()
    except Exception as e:
        print(f"   [ERROR CRITICO] Fallo al inicializar ExcelVisualParser: {e}")
        raise
        
    if not sheet_names:
        sheet_names = [None] # Intenta leer la hoja activa por defecto
        
    for sheet_name in sheet_names:
        if sheet_name:
            print(f"\n   [INFO] Parseando hoja: {sheet_name}")
            
        try:
            all_rows = parser.parse(sheet_name)
        except Exception as e:
            print(f"   [ERROR] Fallo al parsear hoja {sheet_name}: {e}")
            continue
            
        total_rows = len(all_rows)
        if total_rows == 0:
            print(f"   [WARN] La hoja {sheet_name} parece estar vacía o sin formato tabular reconocible.")
            continue
            
        print(f"   [INFO] Filas de datos útiles extraídas: {total_rows}.")
        
        # Estado de contexto continuo por hoja
        last_chapter = None
        last_subchapter = None
        
        i = 0
        chunk_idx = 1
        overlap = 2 # Solapar filas ayuda al modelo a no perder contexto de jerarquía
        
        while i < total_rows:
            end = min(i + chunk_size, total_rows)
            chunk_rows = all_rows[i:end]
            
            chunk_json = json.dumps(chunk_rows, ensure_ascii=False)
            print(f"   [INFO] Bloque {chunk_idx}: Filas {i} a {end} (Enviando JSON al LLM...)")
            
            try:
                partial_boq = extract_boq_from_visual_json(
                    chunk_json,
                    previous_chapter=last_chapter,
                    previous_subchapter=last_subchapter
                )
                
                # PROCESAMIENTO DE VARIANTES (SUFFIXES)
                from services.boq_utils import process_suffix_variants
                partial_boq = process_suffix_variants(partial_boq)
                
                # Actualizar memoria de contexto
                if partial_boq.chapters:
                    last_chapter = partial_boq.chapters[-1].description
                    if partial_boq.chapters[-1].subchapters:
                        last_subchapter = partial_boq.chapters[-1].subchapters[-1].description
                    else:
                        last_subchapter = None
                        
                full_boq = merge_boq_structures(full_boq, partial_boq)
            except Exception as e:
                print(f"   [ERROR] Procesando bloque LLM en hoja {sheet_name}: {e}")
            
            if end >= total_rows:
                break
                
            i += (chunk_size - overlap)
            chunk_idx += 1
    
    # Guardar el BoQ extraído
    if save_path:
        output_file = save_path
    else:
        output_file = os.path.join(OUTPUT_DIR, os.path.basename(excel_path) + ".json")
        
    out_dir = os.path.dirname(output_file)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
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
    
    if not boq_v2.chapters or not boq_v3.chapters:
        print("   [INFO] Saltando alineación de capítulos (V2 o V3 no tienen capítulos definidos).")
        return chapter_map
    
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
    
    if v2_path.endswith(".pdf"):
        boq_v2 = process_pdf_in_chunks(v2_path, save_path=v2_json_path)
    elif v2_path.endswith((".xlsx", ".xls", ".xlsm")):
        boq_v2 = process_excel_in_chunks(v2_path, save_path=v2_json_path)
    else:
        print(f"[ERROR] Archivo V2 no soportado: {v2_path}")
        return None
    
    # 2. Extracción de V3 (Maestro/Template)
    print("\n[2/5] GESTIÓN DE TEMPLATE V3 (MAESTRO)")
    
    # Rutas base para templates por tecnología estáticas
    template_dir = os.path.join("Data", "Templates", technology)
    os.makedirs(template_dir, exist_ok=True)
    v3_json_path_tech = os.path.join(template_dir, "v3_master.json")
    v3_pdf_path_tech = os.path.join(template_dir, "v3_template.pdf")
    
    # Determinar qué PDF y JSON de V3 vamos a usar
    proc_path = None
    target_json = None
    
    # Prioridad 1: Archivo subido explícitamente por el usuario
    if v3_path and os.path.exists(v3_path):
        proc_path = v3_path
        # Buscar el .json generado junto a él (comportamiento de uploaders/wrappers)
        target_json = v3_path.replace(".pdf", ".json").replace(".xlsx", ".json").replace(".xls", ".json")
        print(f"   [INFO] Usando PDF V3 proporcionado por usuario: {proc_path}")
    # Prioridad 2: Template base por tecnología
    elif os.path.exists(v3_pdf_path_tech):
        proc_path = v3_pdf_path_tech
        target_json = v3_json_path_tech
        print(f"   [INFO] Usando PDF V3 genérico de tecnología: {proc_path}")
    else:
        print(f"[ERROR] No se encuentra PDF de template en {v3_pdf_path_tech} ni en {v3_path}")
        return None

    boq_v3 = None
    
    # A. Verificar si ya existe un JSON extraído para este V3
    if target_json and os.path.exists(target_json):
        print(f"   [CACHE] Template V3 procesado encontrado: {target_json}")
        print("   Cargando directamente sin re-procesar PDF...")
        try:
            with open(target_json, "r", encoding="utf-8") as f:
                boq_v3 = BoQ.model_validate_json(f.read())
            print(f"   [SUCCESS] Template V3 cargado de JSON ({len(boq_v3.chapters)} capítulos).")
        except Exception as e:
            print(f"   [ERROR] Corrupción en JSON V3: {e}. Se intentará reprocesar.")
            os.remove(target_json)
            boq_v3 = None

    # B. Si no existe o falló, procesamos exhaustivamente
    if not boq_v3:
        if proc_path.endswith(".pdf"):
            boq_v3 = process_pdf_in_chunks(proc_path, save_path=target_json)
        elif proc_path.endswith((".xlsx", ".xls", ".xlsm")):
            boq_v3 = process_excel_in_chunks(proc_path, save_path=target_json)
        else:
            print(f"[ERROR] Formato V3 no soportado: {proc_path}")
            return None
            
        # Si, aún pidiendo que procese, retorna algo inválido o vacío:
        if not boq_v3:
             print("[ERROR] Fallo estrepitoso generando o cargando BoQ V3")
             return None

    # 3. Alineación jerárquica
    print("\n[3/5] ALINEACIÓN JERÁRQUICA")
    chapter_mapping = align_chapters(boq_v2, boq_v3)
    
    # 4. Indexación Vectorial de V3
    print("\n[4/5] INDEXACIÓN VECTORIAL DE V3")
    v3_flat = flatten_boq_items(boq_v3)
    
    if not v3_flat:
        print("[ERROR] El Template V3 no contiene ítems válidos para mapear (0 ítems extraídos).")
        print("   Por favor revise que el PDF V3 contenga datos en el formato correcto.")
        return None
        
    v3_lookup = {item['id']: item for item in v3_flat}
    
    # Batch processing V3 items
    print(f"   Generando embeddings para {len(v3_flat)} ítems V3 (Batch)...")
    v3_texts = [item['text_for_embedding'] for item in v3_flat]
    v3_embs = get_embeddings_batch(v3_texts)
    
    for idx, item in enumerate(v3_flat):
        item['embedding'] = v3_embs[idx]
        
    print("   Generando corpus BM25 para V3...")
    tokenized_v3_corpus = [tokenize_for_bm25(text) for text in v3_texts]
    v3_bm25_corpus = BM25Plus(tokenized_v3_corpus)
    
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
        rag_ids = [p.correct_v3_id for p in precedents] if precedents else []
        
        if precedents:
            print(f"   [INFO] {len(precedents)} precedentes encontrados para {v2_item['id']}")
            
        # Preparar contexto V2 (Pilar 3)
        v2_neighbors = []
        if idx > 0:
            prev_v2 = v2_flat[idx-1]
            if prev_v2['chapter_desc'] == v2_item['chapter_desc']:
                v2_neighbors.append({"embedding": v2_embs[idx-1], "id": prev_v2['id']})
            else:
                v2_neighbors.append(None)
        else:
            v2_neighbors.append(None)
            
        if idx < len(v2_flat) - 1:
            next_v2 = v2_flat[idx+1]
            if next_v2['chapter_desc'] == v2_item['chapter_desc']:
                v2_neighbors.append({"embedding": v2_embs[idx+1], "id": next_v2['id']})
            else:
                v2_neighbors.append(None)
        else:
            v2_neighbors.append(None)
        
        # C. Búsqueda Vectorial Estándar y Mapeo Híbrido (Multi-Señal)
        candidates = find_top_k_candidates_hierarchical(
            query_text=v2_item['text_for_embedding'],
            query_vec=v2_vec,
            query_chapter=v2_item['chapter_desc'],
            v3_items=v3_flat,
            chapter_mapping=chapter_mapping,
            v3_bm25_corpus=v3_bm25_corpus,
            bm25_weight=0.3,
            k=5,
            query_id=str(v2_item['id']),
            query_unit=v2_item['item_obj'].unit,
            v2_neighbors=v2_neighbors,
            rag_precedent_ids=rag_ids
        )
        
        # D. Precedentes Históricos y Bypass Determinista
        bypass_llm = False
        if candidates and len(candidates) > 0:
            top_cand = candidates[0]
            # Bypass if RAG precedent is found OR raw score is outstanding
            if top_cand.get('components', {}).get('rag_bonus', 0.0) > 0 or top_cand.get('score', 0.0) >= 1.15:
                bypass_llm = True
        
        # E. Refinamiento con IA (con Reglas Globales y Múltiples Precedentes)
        if bypass_llm:
            print(f"   [BYPASS] Match definitivo encontrado para {v2_item['id']} -> Asignando ID {top_cand['id']} directamente.")
            from models.boq_models import ItemMapping, MatchSuggestion
            
            suggestions = []
            for i, c in enumerate(candidates):
                suggestions.append(MatchSuggestion(
                    v3_item_id=c['id'],
                    v3_description=c['desc'],
                    v3_full_item=c.get('item_obj'),
                    v3_chapter=c.get('chapter', ""),
                    v3_subchapter=c.get('subchapter', ""),
                    score=c.get('score', 0.0),
                    score_components=c.get('components', {}),
                    reasoning="[BYPASS AUTOMÁTICO] Asignación directa por Precedente Histórico RAG o Exact Match vectorial." if i == 0 else "Alternativa vectorizada.",
                    source="Historical" if c.get('components', {}).get('rag_bonus', 0.0) > 0 else "Vector"
                ))
            
            mapping_result = ItemMapping(
                v2_item_id=str(v2_item['id']),
                v2_description=v2_item['item_obj'].description,
                v2_full_item=v2_item['item_obj'],
                v2_chapter=v2_item.get('chapter_desc', ""),
                v2_subchapter=v2_item.get('subchapter_desc', ""),
                best_match_v3_id=str(top_cand['id']),
                historical_match_used=(top_cand.get('components', {}).get('rag_bonus', 0.0) > 0),
                global_rule_used=False,
                top_5_suggestions=suggestions,
                thought_trace="BYPASS DETECTADO: El motor vectorial confirmó un precedente histórico o una firma infalible. Se puenteó al LLM para ahorrar tiempo computacional y tokens."
            )
            final_mappings.append(mapping_result)
        else:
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
