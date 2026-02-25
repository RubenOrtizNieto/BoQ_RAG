import os
import shutil
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Import existing logic
# Adjust imports based on where this file is located relative to project root
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), "..", ".."))

from excel_to_pdf import convert_excel_to_pdf
# Import central pipeline
from boq_pipeline import (
    run_full_pipeline as execute_pipeline,
    extract_v2_step,
    extract_v3_step,
    run_mapping_step,
    generate_excel_step,
)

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

        # --- USE THE CENTRAL PIPELINE ---
        job_manager.update_progress(job_id, ProcessingStage.EXTRACTING_TEXT, 30, f"Ejecutando pipeline completo ({technology})...")
        
        # Determine job directory from v2_path (Data/uploads/{job_id}/file)
        job_dir = os.path.dirname(v2_path)
        
        # We need to capture the output path from run_full_pipeline.
        result_excel_path = execute_pipeline(v2_path, v3_path, technology, output_dir=job_dir)
        
        if result_excel_path:
            job.result_path = result_excel_path
            job_manager.update_progress(job_id, ProcessingStage.DONE, 100, "Proceso completado. Excel generado.")
        else:
            job_manager.update_progress(job_id, ProcessingStage.DONE, 100, "Proceso completado (Sin Excel).")

    except BaseException as e:
        import traceback
        error_msg = f"{str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        job_manager.fail_job(job_id, str(e))

async def run_pipeline_wrapper(job_id: str, v2_path: str, v3_path: str, technology: str):
    """
    Async entry point that offloads to the thread executor.
    """
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, run_pipeline_sync, job_id, v2_path, v3_path, technology)

def reprocess_job_sync(job_id: str, action: str):
    job = job_manager.get_job(job_id)
    if not job:
        print(f"[ERROR] Job {job_id} not found for reprocessing.")
        return

    job_manager.update_progress(job_id, ProcessingStage.UPLOAD, 0, f"Iniciando reprocesamiento: {action}")
    
    # Determine base directory and files
    upload_dir = "Data/uploads"
    job_dir = os.path.join(upload_dir, job_id)
    technology = job.technology
    
    # Locate V2 and V3 paths
    v2_pdf_path = None
    v3_pdf_path = None
    
    for filename in os.listdir(job_dir):
        if filename.startswith("v2_") and filename.endswith(".pdf"):
            v2_pdf_path = os.path.join(job_dir, filename)
        elif filename.startswith("v3_") and filename.endswith(".pdf"):
            v3_pdf_path = os.path.join(job_dir, filename)

    if not v3_pdf_path:
        # Fallback to standard if no custom v3 was uploaded
        v3_pdf_path = os.path.join("Data", "Templates", technology, "v3_template.pdf")

    v2_json_path = os.path.join(job_dir, "v2_boq.json")
    v3_json_path = os.path.join("Data", "Templates", technology, "v3_master.json")
    if os.path.exists(os.path.join(job_dir, "v3_master.json")):
        v3_json_path = os.path.join(job_dir, "v3_master.json")

    try:
        if action in ['v2']:
            job_manager.update_progress(job_id, ProcessingStage.EXTRACTING_TEXT, 20, "Re-extrayendo V2 (Legacy)...")
            v2_json_path = extract_v2_step(v2_pdf_path, job_dir)
            if not v2_json_path:
                raise Exception("Fallo en la extracción de V2")

        if action in ['v3']:
            job_manager.update_progress(job_id, ProcessingStage.EXTRACTING_TEXT, 20, "Re-extrayendo V3 (Maestro)...")
            v3_json_path = extract_v3_step(v3_pdf_path, technology, job_dir)
            if not v3_json_path:
                raise Exception("Fallo en la extracción de V3")

        # Cascade mapping logic (Triggered by v2, v3, or mapping action)
        report_path = os.path.join(job_dir, "mapping_report.json")
        if action in ['v2', 'v3', 'mapping']:
            job_manager.update_progress(job_id, ProcessingStage.MAPPING_ITEMS, 50, "Re-calculando mapeo y RAG...")
            
            # Recuperar nombre de proyecto para mantenerlo
            boq_v2_name = job.project_title if job.project_title else "Proyecto X"
            
            report_path = run_mapping_step(v2_json_path, v3_json_path, job_dir, boq_v2_name)
            if not report_path:
                raise Exception("Fallo en el mapeo RAG")

        # Cascade Excel generation logic (Triggered by any action since mapping invalidates excel)
        if action in ['v2', 'v3', 'mapping', 'excel']:
            job_manager.update_progress(job_id, ProcessingStage.GENERATING_REPORT, 80, "Regenerando fichero Excel...")
            filled_output = generate_excel_step(report_path, technology, job_dir)
            if not filled_output:
                raise Exception("Fallo en la generación de Excel")
                
            job.result_path = filled_output
            
        job_manager.update_progress(job_id, ProcessingStage.DONE, 100, "Reprocesamiento completado con éxito.")

    except BaseException as e:
        import traceback
        error_msg = f"{str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        job_manager.fail_job(job_id, str(e))

async def run_reprocess_wrapper(job_id: str, action: str):
    """
    Async entry point for reprocessing that offloads to the thread executor.
    """
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(executor, reprocess_job_sync, job_id, action)
