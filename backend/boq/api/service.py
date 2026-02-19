import uuid
import asyncio
from typing import Dict, Optional, List
from pydantic import BaseModel
from enum import Enum
from datetime import datetime

# --- Data Models for API ---

class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class ProcessingStage(str, Enum):
    UPLOAD = "upload"
    CONVERTING_PDF = "converting_pdf"
    EXTRACTING_TEXT = "extracting_text"
    ALIGNING_CHAPTERS = "aligning_chapters"
    VECTOR_INDEXING = "vector_indexing"
    MAPPING_ITEMS = "mapping_items"
    GENERATING_REPORT = "generating_report"
    DONE = "done"

class Job(BaseModel):
    id: str
    status: JobStatus = JobStatus.PENDING
    stage: ProcessingStage = ProcessingStage.UPLOAD
    progress: float = 0.0  # 0 to 100
    message: str = "Esperando inicio..."
    created_at: datetime = datetime.now()
    result_path: Optional[str] = None
    technology: str = "PV"
    error: Optional[str] = None

# --- Service Class ---

class JobManager:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}

    def create_job(self, technology: str) -> Job:
        job_id = str(uuid.uuid4())
        job = Job(id=job_id, technology=technology)
        self.jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)

    def update_progress(self, job_id: str, stage: ProcessingStage, progress: float, message: str):
        if job_id in self.jobs:
            self.jobs[job_id].stage = stage
            self.jobs[job_id].progress = progress
            self.jobs[job_id].message = message
            if stage == ProcessingStage.DONE:
                self.jobs[job_id].status = JobStatus.COMPLETED

    def fail_job(self, job_id: str, error: str):
        if job_id in self.jobs:
            self.jobs[job_id].status = JobStatus.FAILED
            self.jobs[job_id].error = error
            self.jobs[job_id].message = f"Error: {error}"

    def list_jobs(self, limit: int = 50, technology: Optional[str] = None) -> List[Job]:
        """
        Returns a list of jobs sorted by creation time (descending).
        Optional filtering by technology.
        """
        all_jobs = list(self.jobs.values())
        
        # Filter by technology if provided
        if technology:
            all_jobs = [j for j in all_jobs if j.technology.lower() == technology.lower()]
            
        # Sort by created_at desc
        all_jobs.sort(key=lambda x: x.created_at, reverse=True)
        
        return all_jobs[:limit]

# Global instance
job_manager = JobManager()
