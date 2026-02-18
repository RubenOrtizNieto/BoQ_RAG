import os
import shutil
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Import existing logic
# Adjust imports based on where this file is located relative to project root
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from excel_to_pdf import convert_excel_to_pdf
from boq_pipeline import process_pdf_in_chunks, align_chapters, flatten_boq_items
from services.vector_engine import get_embedding, get_embeddings_batch, find_top_k_candidates_hierarchical
from services.openai_extractor import refine_mapping_with_llm
from services.feedback_service import FeedbackManager
from models.boq_models import MappingReport, BoQ
from export_to_excel import export_report_to_excel # We might need to modify this to accept a specific path or return data
# Note: existing export_to_excel writes to a hardcoded path. We should adapt it or rewrite a small part here.

from .service import job_manager, Job, JobStatus, ProcessingStage

# Thread pool for CPU-bound tasks (like PDF processing)
executor = ThreadPoolExecutor(max_workers=2)

def run_pipeline_sync(job_id: str, v2_path: str, v3_path: str, technology: str):
    """
    Synchronous wrapper for the pipeline logic to be run in a thread.
    """
    job = job_manager.get_job(job_id)
    if not job:
        return

    try:
        # 1. Convert to PDF if Excel
        if v2_path.endswith(".xlsx") or v2_path.endswith(".xls"):
            job_manager.update_progress(job_id, ProcessingStage.CONVERTING_PDF, 10, "Convirtiendo V2 Excel a PDF...")
            v2_pdf = v2_path.replace(".xlsx", ".pdf").replace(".xls", ".pdf")
            convert_excel_to_pdf(v2_path, v2_pdf)
            v2_path = v2_pdf
        
        # Determine V3 path (use default if not provided)
        if not v3_path:
             # Default V3 path based on Technology? Or just a standard one?
             # For now, let's assume a default in Data/Standard
             v3_path = "Data/Standard/v3.pdf" 
             if not os.path.exists(v3_path):
                 raise FileNotFoundError("Default V3 PDF not found and none provided.")

        elif v3_path.endswith(".xlsx") or v3_path.endswith(".xls"):
             job_manager.update_progress(job_id, ProcessingStage.CONVERTING_PDF, 20, "Convirtiendo V3 Excel a PDF...")
             v3_pdf = v3_path.replace(".xlsx", ".pdf").replace(".xls", ".pdf")
             convert_excel_to_pdf(v3_path, v3_pdf)
             v3_path = v3_pdf

        # 2. Extract Text (BoQ Processing)
        job_manager.update_progress(job_id, ProcessingStage.EXTRACTING_TEXT, 30, "Extrayendo contenido de V2...")
        boq_v2 = process_pdf_in_chunks(v2_path)
        
        job_manager.update_progress(job_id, ProcessingStage.EXTRACTING_TEXT, 40, "Extrayendo contenido de V3...")
        boq_v3 = process_pdf_in_chunks(v3_path)

        # 3. Align Chapters
        job_manager.update_progress(job_id, ProcessingStage.ALIGNING_CHAPTERS, 50, "Alineando capítulos...")
        chapter_mapping = align_chapters(boq_v2, boq_v3)

        # 4. Vector Indexing V3
        job_manager.update_progress(job_id, ProcessingStage.VECTOR_INDEXING, 60, "Indexando V3...")
        v3_flat = flatten_boq_items(boq_v3)
        v3_lookup = {item['id']: item for item in v3_flat}
        
        for item in v3_flat:
             # Check if embedding already exists or generate
             if 'embedding' not in item:
                 item['embedding'] = get_embedding(item['text_for_embedding'])

        # 5. Mapping with Feedback
        job_manager.update_progress(job_id, ProcessingStage.MAPPING_ITEMS, 70, "Mapeando ítems con IA y Feedback...")
        feedback_manager = FeedbackManager()
        v2_flat = flatten_boq_items(boq_v2)
        final_mappings = []
        
        total_items = len(v2_flat)
        for idx, v2_item in enumerate(v2_flat):
            # Calculate granular progress
            current_progress = 70 + (idx / total_items) * 20 # 70% to 90%
            if idx % 5 == 0:
                job_manager.update_progress(job_id, ProcessingStage.MAPPING_ITEMS, current_progress, f"Mapeando ítem {idx+1}/{total_items}...")

            v2_vec = get_embedding(v2_item['text_for_embedding'])
            precedents = feedback_manager.find_similar_cases(v2_item['text_for_embedding'], threshold=0.82, top_k=3)
            
            candidates = find_top_k_candidates_hierarchical(
                v2_vec,
                v2_item['chapter_desc'],
                v3_flat,
                chapter_mapping,
                k=5
            )
            
            # Inject historical candidates logic (copied from boq_pipeline)
            for prec in reversed(precedents):
                exists = any(c['id'] == prec.correct_v3_id for c in candidates)
                if not exists and prec.correct_v3_id in v3_lookup:
                    target_v3 = v3_lookup[prec.correct_v3_id]
                    candidates.insert(0, {
                        "id": target_v3['id'],
                        "desc": target_v3['item_obj'].description, # Accessing pydantic model field
                        "unit": target_v3['item_obj'].unit,
                        "item_obj": target_v3['item_obj'],
                        "score": 0.99,
                        "source": "History"
                    })

            global_rules = feedback_manager.get_applicable_rules(v2_item['text_for_embedding'])
            mapping_result = refine_mapping_with_llm(v2_item, candidates, precedents, global_rules)
            final_mappings.append(mapping_result)

        # 6. Generate Report/Excel
        job_manager.update_progress(job_id, ProcessingStage.GENERATING_REPORT, 95, "Generando Excel final...")
        
        report = MappingReport(
            project_title=f"Mapping: {boq_v2.project_name}",
            mappings=final_mappings
        )
        
        # Save JSON Report
        # Use job-specific directory
        import json
        output_dir = os.path.dirname(v2_path) # Same as upload dir
        report_path = os.path.join(output_dir, "mapping_report.json")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))
            
        # Generate Excel (We need to adapt export_to_excel logic here or import a modified function)
        # For now, let's implement a simplified version of export here or call a modified version.
        # Ideally, we refactor export_to_excel.py to accept path arguments.
        # Let's import pandas and do it here or call a function.
        # To avoid duplicating code, I will ASSUME I can modify export_to_excel.py to be importable and usable with specific paths.
        
        # RE-USING export logic by modifying export_to_excel.py momentarily? 
        # Better: Copy the logic or make export_to_excel more flexible.
        # I'll use a local function based on export_to_excel Logic for safety and isolation.
        
        excel_path = os.path.join(output_dir, "boq_mapped.xlsx")
        _generate_excel_file(report, excel_path)

        job.result_path = excel_path
        job_manager.update_progress(job_id, ProcessingStage.DONE, 100, "Proceso completado.")

    except Exception as e:
        import traceback
        error_msg = f"{str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        job_manager.fail_job(job_id, str(e))

def _generate_excel_file(report: MappingReport, output_path: str):
    import pandas as pd
    
    rows = []
    for m in report.mappings:
        # Simplify rich formatting for now, or copy helper
        # Using basic export for speed
        v2_full = m.v2_full_item
        v2_desc = m.v2_description
        
        suggestions = m.top_5_suggestions[:3]
        sug_text = []
        for s in suggestions:
            sug_text.append(f"{s.v3_item_id}: {s.v3_description} ({s.score:.2f})")
            
        row = {
            "v2_id": m.v2_item_id,
            "v2_desc": v2_desc,
            "v2_unit": v2_full.unit if v2_full else "",
            "v2_qty": v2_full.quantity if v2_full else 0,
            "suggestion_1": sug_text[0] if len(sug_text) > 0 else "",
            "suggestion_2": sug_text[1] if len(sug_text) > 1 else "",
            "suggestion_3": sug_text[2] if len(sug_text) > 2 else "",
            "correct_v3_id": "",
            "notes": ""
        }
        rows.append(row)
        
    df = pd.DataFrame(rows)
    df.to_excel(output_path, index=False)


async def run_pipeline_wrapper(job_id: str, v2_path: str, v3_path: str, technology: str):
    """
    Async entry point that offloads to the thread executor.
    """
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, run_pipeline_sync, job_id, v2_path, v3_path, technology)
