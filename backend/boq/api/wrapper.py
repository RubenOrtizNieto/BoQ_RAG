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
from boq_pipeline import run_full_pipeline as execute_pipeline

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
        # 1. Determinar V3 path (use default if not provided)
        if not v3_path:
             # Default V3 path based on Technology? Or just a standard one?
             # Para la extracción en Excel, si no hay PDF, buscamos el XLS
             v3_path = "Data/Standard/v3_template.xlsx"
             if not os.path.exists(v3_path):
                 v3_path = "Data/Standard/v3.pdf"
                 if not os.path.exists(v3_path):
                     raise FileNotFoundError("Default V3 PDF or Excel not found and none provided.")

        job_manager.update_progress(job_id, ProcessingStage.CONVERTING_PDF, 10, "Validando archivos de origen...")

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

    except Exception as e:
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
