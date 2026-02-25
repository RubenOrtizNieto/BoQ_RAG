from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException, BackgroundTasks, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional
import shutil
import os
import uuid

from .auth import Token, authenticate_user, create_access_token, get_current_active_user, fake_users_db
from .service import job_manager, Job, JobStatus
from .wrapper import run_pipeline_wrapper, run_reprocess_wrapper
from services.feedback_service import FeedbackManager

# Import feedback models
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models.boq_models import FeedbackSubmission, MappingCorrection

app = FastAPI(title="BoQ Extractor API", version="1.0.0")

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Directories ---
UPLOAD_DIR = "Data/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# --- Auth Endpoints ---

@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    user = authenticate_user(fake_users_db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    # access_token = create_access_token(
    #     data={"sub": user.username}, expires_delta=access_token_expires
    # )
    
    # DEV MODE: Return static token
    access_token = "dev-static-secret-token"
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/users/me")
async def read_users_me(current_user = Depends(get_current_active_user)):
    return current_user

# --- Process Endpoints ---

@app.post("/upload", response_model=Job)
async def upload_files(
    background_tasks: BackgroundTasks,
    file_v2: UploadFile = File(...),
    file_v3: Optional[UploadFile] = File(None), # Optional, can use default if not provided
    technology: str = Form("PV"),
    current_user = Depends(get_current_active_user)
):
    """
    Uploads Excel/PDF files and starts the background processing job.
    """
    job = job_manager.create_job(technology)
    
    # Save files
    job_dir = os.path.join(UPLOAD_DIR, job.id)
    os.makedirs(job_dir, exist_ok=True)
    
    v2_path = os.path.join(job_dir, f"v2_{file_v2.filename}")
    with open(v2_path, "wb") as buffer:
        shutil.copyfileobj(file_v2.file, buffer)
        
    v3_path = None
    if file_v3:
        v3_path = os.path.join(job_dir, f"v3_{file_v3.filename}")
        with open(v3_path, "wb") as buffer:
            shutil.copyfileobj(file_v3.file, buffer)
    
    # Start background task
    background_tasks.add_task(run_pipeline_wrapper, job.id, v2_path, v3_path, technology)
    
    return job

@app.get("/jobs", response_model=List[Job])
async def list_jobs(
    limit: int = 50, 
    technology: Optional[str] = None,
    current_user = Depends(get_current_active_user)
):
    """
    List recent jobs with optional filtering.
    """
    return job_manager.list_jobs(limit, technology)

@app.get("/status/{job_id}", response_model=Job)
async def get_status(job_id: str, current_user = Depends(get_current_active_user)):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.get("/result/{job_id}")
async def get_result(job_id: str, traceability: bool = True):
    """
    Returns the final generated Excel file. 
    If traceability=false, dynamically regenerates a clean spreadsheet without AI notes.
    """
    import asyncio
    job = job_manager.get_job(job_id)
    if not job:
          raise HTTPException(status_code=404, detail="Job not found")
          
    if job.status != JobStatus.COMPLETED or not job.result_path:
        # Check if it failed
        if job.status == JobStatus.FAILED:
             raise HTTPException(status_code=400, detail=f"Job failed: {job.error}")
        raise HTTPException(status_code=400, detail="Result not ready yet.")
    
    # Check if result file exists
    if not os.path.exists(job.result_path):
         raise HTTPException(status_code=500, detail=f"Result file missing on server: {job.result_path}")
    
    # Dynamic generation for clean template
    job_dir = os.path.dirname(job.result_path)
    output_path = job.result_path
    filename = os.path.basename(job.result_path)

    if not traceability:
        # 1. Caching Strategy: Serve immediately if already generated
        clean_files = [f for f in os.listdir(job_dir) if f.startswith("clean_") and f.endswith(".xlsx")]
        if clean_files:
            output_path = os.path.join(job_dir, clean_files[0])
            filename = f"Limpio_{job.v2_file_name or os.path.basename(job.result_path)}"
        else:
            # 2. Asynchronous Event-Loop Unblocking Generation
            report_path = os.path.join(job_dir, "mapping_report.json")
            v3_files = [f for f in os.listdir(job_dir) if f.startswith("v3_") and f.endswith(".xlsx") and "filled" not in f]
            v3_template = os.path.join(job_dir, v3_files[0]) if v3_files else "Data/Standard/v3_template.xlsx"
            
            if os.path.exists(report_path) and os.path.exists(v3_template):
                try:
                    clean_output = os.path.join(job_dir, f"clean_{uuid.uuid4().hex[:6]}.xlsx")
                    
                    def _sync_generate():
                        import json
                        from models.boq_models import MappingReport
                        from services.template_filler import TemplateFiller
                        
                        with open(report_path, "r", encoding="utf-8") as f:
                            report = MappingReport.model_validate(json.load(f))
                        
                        filler = TemplateFiller(v3_template)
                        filler.load_template()
                        filler.fill_and_save(report.mappings, clean_output, include_traceability=False)

                    # Execute CPU-intensive task in a separate thread
                    await asyncio.to_thread(_sync_generate)
                    
                    output_path = clean_output
                    filename = f"Limpio_{job.v2_file_name or os.path.basename(job.result_path)}"
                except Exception as e:
                    print(f"[ERROR] Could not generate clean excel: {e}")
                    # Fallback to the default one if generation fails
    
    # Custom naming for the downloaded result file
    if traceability and job.v2_file_name:
        base, _ = os.path.splitext(job.v2_file_name)
        filename = f"{base}_Tentative_for_reveiw.xlsx"

    return FileResponse(
        output_path, 
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename
    )

class JobTitleUpdate(BaseModel):
    title: str

@app.patch("/jobs/{job_id}/title")
async def update_job_title_endpoint(
    job_id: str,
    update_data: JobTitleUpdate,
    current_user = Depends(get_current_active_user)
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=400, detail="Cannot update title while job is processing")

    # Update memory and jobs.json
    job_manager.update_job_title(job_id, update_data.title)

    # Update mapping_report.json if exists
    job_dir = os.path.dirname(job.result_path) if job.result_path else os.path.join(UPLOAD_DIR, job_id)
    report_path = os.path.join(job_dir, "mapping_report.json")
    
    # Fallback if report is not found at the result_path dir (which was a known issue in other endpoints)
    if not os.path.exists(report_path):
        report_path = os.path.join(UPLOAD_DIR, job_id, "mapping_report.json")
    
    if os.path.exists(report_path):
        import json
        import uuid
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                report_data = json.load(f)
            
            report_data["project_title"] = update_data.title
            
            tmp_path = report_path + f".tmp.{uuid.uuid4().hex[:6]}"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, report_path)
            
        except Exception as e:
            print(f"[ERROR] Could not update title in JSON report: {e}")
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.remove(tmp_path)
            
    return {"message": "Job title updated successfully", "new_title": update_data.title}

@app.delete("/jobs/{job_id}")
async def delete_job_endpoint(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Clean up files
    job_dir = os.path.join(UPLOAD_DIR, job_id)
    if os.path.exists(job_dir):
        shutil.rmtree(job_dir, ignore_errors=True)
    
    # Remove from manager
    job_manager.delete_job(job_id)
    return {"message": f"Job {job_id} deleted successfully."}

class ReprocessRequest(BaseModel):
    action: str

@app.post("/jobs/{job_id}/reprocess")
async def reprocess_job_endpoint(
    job_id: str,
    request: ReprocessRequest,
    background_tasks: BackgroundTasks,
    current_user = Depends(get_current_active_user)
):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if request.action not in ["v2", "v3", "mapping", "excel"]:
        raise HTTPException(status_code=400, detail="Invalid action. Must be 'v2', 'v3', 'mapping' or 'excel'.")

    # Prevent concurrent reprocessing
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=400, detail="Job is already processing")

    # Start background task (wrapper updates the status and progress)
    background_tasks.add_task(run_reprocess_wrapper, job.id, request.action)
    
    return {"message": f"Reprocessing started for action: {request.action}"}

@app.get("/result/{job_id}/json")
async def get_result_json(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
          raise HTTPException(status_code=404, detail="Job not found")

    # The JSON report is always in the same directory as the result path (or job dir)
    # We can rely on the job directory structure.
    # UPLOAD_DIR / job_id / mapping_report.json
    
    job_dir = os.path.join(UPLOAD_DIR, job_id)
    report_path = os.path.join(job_dir, "mapping_report.json")
    
    if not os.path.exists(report_path):
         # Try deriving from result path if logic changed
         if job.result_path:
             report_path = os.path.dirname(job.result_path) + "/mapping_report.json"
             
    if not os.path.exists(report_path):
         raise HTTPException(status_code=404, detail="JSON Report file not found")

    return FileResponse(report_path, media_type="application/json")


# --- Feedback Endpoints ---
@app.post("/feedback/{job_id}")
async def submit_feedback(
    job_id: str,
    feedback: FeedbackSubmission,
    current_user = Depends(get_current_active_user)
):
    """
    Save user feedback/corrections for mapping review.
    Stores corrections in a JSON file alongside the job results and updates RAG DB.
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    if job.status == JobStatus.PROCESSING:
        raise HTTPException(status_code=400, detail="No se puede guardar progreso mientras el trabajo se está reprocesando.")
    
    # Save feedback to job directory
    job_dir = os.path.dirname(job.result_path) if job.result_path else os.path.join(UPLOAD_DIR, job_id)
    feedback_path = os.path.join(job_dir, "user_feedback.json")
    
    # Add timestamp
    from datetime import datetime
    feedback.submitted_at = datetime.now().isoformat()
    
    with open(feedback_path, 'w', encoding='utf-8') as f:
        import json
        json.dump(feedback.dict(), f, indent=2, ensure_ascii=False)
        
    # INTEGRATE WITH RAG FEEDBACK SYSTEM & UPDATE SSOT REPORT
    report_path = os.path.join(job_dir, "mapping_report.json")
    if os.path.exists(report_path):
        import json
        import uuid
        from models.boq_models import MappingReport
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                report_data = json.load(f)
                
            report = MappingReport.model_validate(report_data)
            feedback_manager = FeedbackManager()
            
            report_modified = False
            
            for correction in feedback.corrections:
                if correction.status == "confirmed":
                     # Update the mapping report (SSOT)
                     matched_item = next((item for item in report.mappings if item.v2_item_id == correction.v2_item_id), None)
                     
                     if matched_item:
                         # Force update the destinations chosen by user
                         matched_item.best_match_destinations = correction.selected_destinations
                         report_modified = True
                         
                         if correction.selected_destinations:
                             # Add to RAG
                             v2_unit = matched_item.v2_full_item.unit if matched_item.v2_full_item else ""
                             notes_text = f" | Notas: {matched_item.v2_full_item.notes}" if matched_item.v2_full_item and matched_item.v2_full_item.notes else ""
                             chars_text = f" | Caracteristicas: {', '.join(matched_item.v2_full_item.characteristics)}" if matched_item.v2_full_item and matched_item.v2_full_item.characteristics else ""
                             
                             rich_context = (
                                 f"Capítulo: {matched_item.v2_chapter} | "
                                 f"Subcapítulo: {matched_item.v2_subchapter} | "
                                 f"Ítem: {matched_item.v2_description} | "
                                 f"Unidad: {v2_unit}"
                                 f"{notes_text}{chars_text}"
                             ).strip()
                             
                             for dest in correction.selected_destinations:
                                 feedback_manager.add_feedback(
                                     v2_text=rich_context,
                                     v3_id=dest.v3_id,
                                     v3_desc="Validado por el usuario en Interfaz React",
                                     comment=correction.comment or "Sin comentario.",
                                     resolution="validate",
                                     v2_id=matched_item.v2_item_id
                                 )
                                 
            # Atomic Write for the SSOT mapping report
            if report_modified:
                tmp_path = report_path + f".tmp.{uuid.uuid4().hex[:6]}"
                with open(tmp_path, "w", encoding="utf-8") as f:
                    f.write(report.model_dump_json(indent=2))
                os.replace(tmp_path, report_path)
                
        except Exception as e:
            print(f"[ERROR] No se pudo integrar feedback al RAG o actualizar SSOT: {e}")
            if 'tmp_path' in locals() and os.path.exists(tmp_path):
                os.remove(tmp_path)
    
    return {"message": "Feedback saved and RAG updated successfully", "corrections_count": len(feedback.corrections)}


# --- Legacy/Mock Endpoints for Data Page ---
@app.post("/process-boq")
async def process_boq_legacy(file: UploadFile = File(...), current_user = Depends(get_current_active_user)):
    return [
        {"id": "mock1", "detected": "Mock Item 1 (Legacy)", "suggestions": ["Opt A", "Opt B"]},
        {"id": "mock2", "detected": "Mock Item 2 (Legacy)", "suggestions": ["Opt C"]}
    ]

@app.post("/confirm-mappings")
async def confirm_mappings_legacy(mappings: dict, current_user = Depends(get_current_active_user)):
    return {"message": "Legacy mappings confirmed (Mock)"}
