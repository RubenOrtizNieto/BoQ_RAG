import os
import json
import re
import uuid
import numpy as np
import pdfplumber
from services.openai_extractor import extract_partial_boq, refine_mapping_with_llm
from services.boq_utils import merge_boq_structures, flatten_boq_items
from services.vector_engine import get_embedding, get_embeddings_batch, find_top_k_candidates_hierarchical, tokenize_for_bm25
from services.feedback_service import FeedbackManager
from models.boq_models import BoQ, MappingReport
from rank_bm25 import BM25Plus

OUTPUT_DIR = "boq_extractor_embeddings/outputs/extractions"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Instancia global del feedback
feedback_manager = FeedbackManager()

import pymupdf4llm

def _prune_markdown_empty_columns(md_text: str) -> str:
    """Elimina columnas de tablas Markdown que están completamente vacías para ahorrar tokens."""
    lines = md_text.split('\n')
    new_lines = []
    
    in_table = False
    table_lines = []
    
    def process_table(t_lines):
        if not t_lines: return []
        parsed_rows = []
        max_cols = 0
        for line in t_lines:
            cols = [col.strip() for col in line.strip().strip('|').split('|')]
            parsed_rows.append(cols)
            max_cols = max(max_cols, len(cols))
            
        empty_col_indices = set(range(max_cols))
        
        for r_idx, row in enumerate(parsed_rows):
            if all(c.replace('-', '').replace(':', '').strip() == '' for c in row) and r_idx == 1:
                continue
            for c_idx, val in enumerate(row):
                if val != '' and val != ' ':
                    if c_idx in empty_col_indices:
                        empty_col_indices.remove(c_idx)
                        
        if len(empty_col_indices) == 0:
            return t_lines
            
        new_t_lines = []
        for row in parsed_rows:
            new_row = []
            for c_idx, val in enumerate(row):
                if c_idx not in empty_col_indices:
                    new_row.append(val)
            # Evitar crear tablas vacías
            if any(c.strip() for c in new_row if c.replace('-', '').replace(':', '').strip()):
                new_t_lines.append("| " + " | ".join(new_row) + " |")
            elif all(c.replace('-', '').replace(':', '').strip() == '' for c in new_row):
                 new_t_lines.append("| " + " | ".join(new_row) + " |")
        return new_t_lines

    for line in lines:
        if line.strip().startswith('|'):
            in_table = True
            table_lines.append(line)
        else:
            if in_table:
                new_lines.extend(process_table(table_lines))
                table_lines = []
                in_table = False
            new_lines.append(line)
            
    if in_table:
        new_lines.extend(process_table(table_lines))
        
    return '\n'.join(new_lines)


def process_pdf_page_by_page(pdf_path: str, save_path: str = None) -> BoQ:
    """
    Procesa un PDF página por página usando pymupdf4llm para obtener Markdown estructurado.
    Mantiene el contexto jerárquico entre páginas.
    """
    full_boq = BoQ(project_name="Extracción Estructurada Markdown", chapters=[])
    
    print(f"\n[INFO] Procesando PDF con pymupdf4llm (Markdown): {pdf_path}")
    
    try:
        md_text = pymupdf4llm.to_markdown(pdf_path)
        
        pages = md_text.split("\n\n---\n\n")
        if len(pages) == 1:
             pages = md_text.split("\n\f\n")
             
        print(f"   [INFO] Documento convertido a Markdown. Detectadas aprox {len(pages)} secciones/páginas.")
        
    except Exception as e:
        print(f"   [ERROR CRITICO] Fallo al convertir PDF a Markdown: {e}")
        raise
        
    # Estado de contexto continuo
    last_chapter = None
    last_subchapter = None
    last_table_header = None
    
    for idx, page_content in enumerate(pages):
        if not page_content.strip():
            continue
            
        # 1. Poda de columnas vacías (Tree-Shaking)
        page_content = _prune_markdown_empty_columns(page_content)
        
        # 2. Inyección de Cabeceras en Tablas Fracturadas
        lines = page_content.split('\n')
        
        is_broken_table = False
        first_contentful_idx = -1
        for i, line in enumerate(lines):
            if line.strip():
                first_contentful_idx = i
                break
                
        if first_contentful_idx != -1 and lines[first_contentful_idx].strip().startswith('|'):
            has_separator = False
            for i in range(first_contentful_idx + 1, min(first_contentful_idx + 3, len(lines))):
                if '---' in lines[i]:
                    has_separator = True
                    break
            if not has_separator and last_table_header:
                is_broken_table = True
                
        if is_broken_table and last_table_header:
            print(f"   [INFO] Tabla fracturada detectada al inicio de la pág {idx+1}. Inyectando cabecera previa.")
            lines = lines[:first_contentful_idx] + last_table_header + lines[first_contentful_idx:]
            page_content = '\n'.join(lines)
            
        # Actualizar la última cabecera detectada en esta página
        current_page_last_header = None
        for i in range(len(lines) - 1):
            if lines[i].strip().startswith('|') and '---' in lines[i+1] and lines[i+1].strip().startswith('|'):
                current_page_last_header = [lines[i], lines[i+1]]
                
        if current_page_last_header:
            last_table_header = current_page_last_header

        print(f"   [INFO] Procesando Página/Sección {idx+1}/{len(pages)} (Enviando al LLM...)")
        
        partial_boq = extract_partial_boq(
            page_content,
            previous_chapter=last_chapter,
            previous_subchapter=last_subchapter
        )
        
        # PROCESAMIENTO DE VARIANTES (SUFFIXES)
        from services.boq_utils import process_suffix_variants
        partial_boq = process_suffix_variants(partial_boq)
        
        # Actualizar memoria de contexto
        if partial_boq.chapters:
            last_chapter = partial_boq.chapters[-1].description
            # Buscar último subcapítulo con ítems para mantener el hilo
            valid_sub = [s for s in partial_boq.chapters[-1].subchapters if s.description]
            if valid_sub:
                last_subchapter = valid_sub[-1].description
            else:
                last_subchapter = None
                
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

def extract_v2_step(v2_path: str, output_dir: str) -> str:
    print(f"\n[1/5] EXTRACCIÓN DE V2 (LEGACY) - {v2_path}")
    v2_json_path = os.path.join(output_dir, "v2_boq.json") if output_dir else None
    boq_v2 = process_pdf_page_by_page(v2_path, save_path=v2_json_path)
    if boq_v2 and v2_json_path:
        return v2_json_path
    return None

def extract_v3_step(v3_path: str, technology: str, output_dir: str) -> str:
    print(f"\n[2/5] GESTIÓN DE TEMPLATE V3 (MAESTRO) - {technology}")
    template_dir = os.path.join("Data", "Templates", technology)
    os.makedirs(template_dir, exist_ok=True)
    v3_json_path_tech = os.path.join(template_dir, "v3_master.json")
    v3_pdf_path_tech = os.path.join(template_dir, "v3_template.pdf")
    
    proc_path = None
    target_json = None
    
    if v3_path and os.path.exists(v3_path):
        proc_path = v3_path
        target_json = v3_path.replace(".pdf", ".json").replace(".xlsx", ".json").replace(".xls", ".json")
        print(f"   [INFO] Usando PDF V3 proporcionado por usuario: {proc_path}")
    elif os.path.exists(v3_pdf_path_tech):
        proc_path = v3_pdf_path_tech
        target_json = v3_json_path_tech
        print(f"   [INFO] Usando PDF V3 genérico de tecnología: {proc_path}")
    else:
        print(f"[ERROR] No se encuentra PDF de template en {v3_pdf_path_tech} ni en {v3_path}")
        return None

    boq_v3 = None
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

    if not boq_v3:
        boq_v3 = process_pdf_page_by_page(proc_path, save_path=target_json)
        if not boq_v3:
             print("[ERROR] Fallo estrepitoso generando o cargando BoQ V3")
             return None
             
    return target_json

def run_mapping_step(v2_json_path: str, v3_json_path: str, output_dir: str, boq_v2_name: str) -> str:
    print("\n[3,4,5/5] ALINEACIÓN, INDEXACIÓN Y MAPEO INTELIGENTE (RAG)")
    
    # Load BoQs
    with open(v2_json_path, "r", encoding="utf-8") as f:
        boq_v2 = BoQ.model_validate_json(f.read())
    with open(v3_json_path, "r", encoding="utf-8") as f:
        boq_v3 = BoQ.model_validate_json(f.read())
        
    chapter_mapping = align_chapters(boq_v2, boq_v3)
    
    v3_flat = flatten_boq_items(boq_v3)
    if not v3_flat:
        print("[ERROR] El Template V3 no contiene ítems válidos para mapear (0 ítems extraídos).")
        return None
        
    v3_lookup = {item['id']: item for item in v3_flat}
    print(f"   Generando embeddings para {len(v3_flat)} ítems V3 (Batch)...")
    v3_texts = [item['text_for_embedding'] for item in v3_flat]
    v3_embs = get_embeddings_batch(v3_texts)
    
    for idx, item in enumerate(v3_flat):
        item['embedding'] = v3_embs[idx]
        
    print("   Generando corpus BM25 para V3...")
    tokenized_v3_corpus = [tokenize_for_bm25(text) for text in v3_texts]
    v3_bm25_corpus = BM25Plus(tokenized_v3_corpus)
    
    print("\n[5/5] MAPEO INTELIGENTE CON FEEDBACK RAG")
    v2_flat = flatten_boq_items(boq_v2)
    final_mappings = []
    
    print(f"   Generando embeddings para {len(v2_flat)} ítems V2 (Batch)...")
    v2_texts = [item['text_for_embedding'] for item in v2_flat]
    v2_embs = get_embeddings_batch(v2_texts)
    
    print(f"   Procesando mapeo para {len(v2_flat)} ítems...")
    
    for idx, v2_item in enumerate(v2_flat):
        v2_vec = v2_embs[idx]
        precedents = feedback_manager.find_similar_cases(v2_item['text_for_embedding'], threshold=0.82, top_k=3)
        rag_ids = [p.correct_v3_id for p in precedents] if precedents else []
        
        if precedents:
            print(f"   [INFO] {len(precedents)} precedentes encontrados para {v2_item['id']}")
            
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
        
        from services.openai_extractor import decompose_composite_query
        
        desc_lower = v2_item['item_obj'].description.lower()
        is_potentially_composite = " y " in desc_lower or " e " in desc_lower or "," in desc_lower or len(v2_item['item_obj'].description.split()) > 8
        
        if is_potentially_composite:
            sub_queries_texts = decompose_composite_query(v2_item['item_obj'].description)
        else:
            sub_queries_texts = [v2_item['item_obj'].description]
            
        pooled_candidates = {}
        
        for sub_text in sub_queries_texts:
            if sub_text != v2_item['item_obj'].description:
                chap = v2_item.get('chapter_desc', '')
                subchap = v2_item.get('subchapter_desc', '')
                unit = getattr(v2_item['item_obj'], 'unit', '') or ""
                notes_text = f" | Notas: {v2_item['item_obj'].notes}" if getattr(v2_item['item_obj'], 'notes', None) else ""
                chars_text = f" | Caracteristicas: {', '.join(v2_item['item_obj'].characteristics)}" if getattr(v2_item['item_obj'], 'characteristics', None) else ""
                
                rich_sub_text = (
                    f"Capítulo: {chap} | "
                    f"Subcapítulo: {subchap} | "
                    f"Ítem: {sub_text} | "
                    f"Unidad: {unit}"
                    f"{notes_text}{chars_text}"
                ).strip()
                
                sub_vec = get_embedding(rich_sub_text)
            else:
                sub_vec = v2_vec
            
            sub_candidates = find_top_k_candidates_hierarchical(
                query_text=sub_text,
                query_vec=sub_vec,
                query_chapter=v2_item.get('chapter_desc', ''),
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
            
            for cand in sub_candidates:
                cid = cand['id']
                if cid not in pooled_candidates or cand['score'] > pooled_candidates[cid]['score']:
                    pooled_candidates[cid] = cand
                    
        candidates = list(pooled_candidates.values())
        candidates.sort(key=lambda x: x['score'], reverse=True)
        candidates = candidates[:10]
        
        bypass_llm = False
        if candidates and len(candidates) > 0:
            top_cand = candidates[0]
            if top_cand.get('components', {}).get('rag_bonus', 0.0) > 0 or top_cand.get('score', 0.0) >= 1.15:
                bypass_llm = True
        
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
                best_match_destinations=[{"v3_id": str(top_cand['id']), "assigned_absolute_quantity": None}],
                historical_match_used=(top_cand.get('components', {}).get('rag_bonus', 0.0) > 0),
                global_rule_used=False,
                top_5_suggestions=suggestions,
                thought_trace="BYPASS DETECTADO: El motor vectorial confirmó un precedente histórico o una firma infalible. Se puenteó LLM."
            )
            final_mappings.append(mapping_result)
        else:
            global_rules = feedback_manager.get_applicable_rules(v2_item['text_for_embedding'])
            mapping_result = refine_mapping_with_llm(v2_item, candidates, precedents, global_rules)
            final_mappings.append(mapping_result)
        
        if (idx + 1) % 5 == 0:
            print(f"   Progreso: {idx + 1}/{len(v2_flat)}")

    report = MappingReport(
        project_title=f"Mapping: {boq_v2_name}",
        mappings=final_mappings
    )
    
    output_base = output_dir if output_dir else OUTPUT_DIR
    os.makedirs(output_base, exist_ok=True)
    report_path = os.path.join(output_base, "mapping_report.json")
    
    # Atomic write to prevent race conditions
    tmp_path = report_path + f".tmp.{uuid.uuid4().hex[:6]}"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))
        os.replace(tmp_path, report_path)
    except Exception as e:
        print(f"[ERROR] No se pudo guardar json de forma atómica: {e}")
        # Fallback
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
            
    print(f"   [SUCCESS] Reporte JSON guardado en: {report_path}")
    return report_path

def run_full_pipeline(v2_path: str, v3_path: str, technology: str = "PV", output_dir: str = None):
    """
    Pipeline completo original, ahora usando los métodos modulares.
    """
    print("\n" + "="*80)
    print(f"[START] INICIANDO PIPELINE DE ANÁLISIS Y COMPARACIÓN DE BOQ ({technology})")
    print("="*80)
    
    # 1. Extracción V2
    v2_json_path = extract_v2_step(v2_path, output_dir)
    if not v2_json_path:
        return None
        
    # 2. Extracción V3
    v3_json_path = extract_v3_step(v3_path, technology, output_dir)
    if not v3_json_path:
        return None
        
    # Extraer nombre del proyecto
    with open(v2_json_path, "r", encoding="utf-8") as f:
        boq_v2_dict = json.load(f)
        boq_v2_name = boq_v2_dict.get("project_name", "Proyecto X")
        
    # 3. Mapeo
    report_path = run_mapping_step(v2_json_path, v3_json_path, output_dir, boq_v2_name)
    if not report_path:
        return None

    
def generate_excel_step(report_path: str, technology: str, output_dir: str) -> str:
    print(f"\n[6/6] RELLENO DE PLANTILLA V3 ({technology})")
    template_dir = os.path.join("Data", "Templates", technology)
    template_name = "v3_template.xlsx"
    v3_excel_template = os.path.join(template_dir, template_name)
    
    if not os.path.exists(v3_excel_template):
        print(f"[WARN] Plantilla Excel no encontrada en '{v3_excel_template}'. Buscando genérica en Data/Standard/v3_template.xlsx.")
        v3_excel_template = "Data/Standard/v3_template.xlsx"

    output_base = output_dir if output_dir else OUTPUT_DIR
    filled_output = os.path.join(output_base, f"v3_filled_boq_{technology}_{uuid.uuid4().hex[:6]}.xlsx")
    
    if os.path.exists(v3_excel_template):
        from services.template_filler import TemplateFiller
        from models.boq_models import MappingReport
        import json
        
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                report = MappingReport.model_validate(json.load(f))
                
            filler = TemplateFiller(v3_excel_template)
            filler.load_template()
            filler.fill_and_save(report.mappings, filled_output)
            print(f"   [SUCCESS] Excel generado: {filled_output}")
            
            # Print basic stats
            total_items = len(report.mappings)
            with_historical = sum(1 for m in report.mappings if m.historical_match_used)
            print("\n" + "="*80)
            print("[SUCCESS] PIPELINE COMPLETADO")
            print("="*80)
            print(f"   [INFO] Ítems procesados: {total_items}")
            print(f"   [INFO] Matches históricos usados: {with_historical}")
            print(f"   [INFO] Reporte JSON: {report_path}")
            print(f"   [INFO] Excel Relleno: {filled_output}")
            print("="*80 + "\n")
            
            return filled_output
        except Exception as e:
            print(f"[ERROR] Error al rellenar plantilla: {e}")
            return None
    else:
        print(f"\n[WARN] No se encontró plantilla Excel V3 en: {v3_excel_template}")
        print("   Saltando paso de relleno de plantilla.")
        return None

def run_full_pipeline(v2_path: str, v3_path: str, technology: str = "PV", output_dir: str = None):
    """
    Pipeline completo original, ahora usando los métodos modulares.
    """
    print("\n" + "="*80)
    print(f"[START] INICIANDO PIPELINE DE ANÁLISIS Y COMPARACIÓN DE BOQ ({technology})")
    print("="*80)
    
    # 1. Extracción V2
    v2_json_path = extract_v2_step(v2_path, output_dir)
    if not v2_json_path:
        return None
        
    # 2. Extracción V3
    v3_json_path = extract_v3_step(v3_path, technology, output_dir)
    if not v3_json_path:
        return None
        
    # Extraer nombre del proyecto
    import json
    with open(v2_json_path, "r", encoding="utf-8") as f:
        boq_v2_dict = json.load(f)
        boq_v2_name = boq_v2_dict.get("project_name", "Proyecto X")
        
    # 3. Mapeo
    report_path = run_mapping_step(v2_json_path, v3_json_path, output_dir, boq_v2_name)
    if not report_path:
        return None

    # 4. Generación Excel
    filled_output = generate_excel_step(report_path, technology, output_dir)
    return filled_output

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
