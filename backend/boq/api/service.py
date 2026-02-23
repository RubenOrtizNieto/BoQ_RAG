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
    v2_file_name: Optional[str] = None
    v3_file_name: Optional[str] = None
    project_title: Optional[str] = None

# --- Service Class ---

import json
import os

JOBS_FILE = "Data/jobs.json"

class JobManager:
    def __init__(self):
        self.jobs: Dict[str, Job] = {}
        self._load_jobs()

    def _load_jobs(self):
        if os.path.exists(JOBS_FILE):
            try:
                with open(JOBS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for job_data in data:
                        job = Job(**job_data)
                        self.jobs[job.id] = job
            except Exception as e:
                print(f"Error loading jobs: {e}")

    def _save_jobs(self):
        try:
            os.makedirs(os.path.dirname(JOBS_FILE), exist_ok=True)
            with open(JOBS_FILE, 'w', encoding='utf-8') as f:
                # Convert jobs to dicts
                data = [job.dict() for job in self.jobs.values()]
                # JSON dump handles datetime if Pydantic .dict() provides string or if we use default=str
                # Pydantic v1 .dict() keeps datetime objects usually. We need a default serializer.
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            print(f"Error saving jobs: {e}")

    def create_job(self, technology: str, v2_file_name: Optional[str] = None, v3_file_name: Optional[str] = None) -> Job:
        job_id = str(uuid.uuid4())
        project_title = v2_file_name if v2_file_name else f"Job {job_id[:8]}"
        job = Job(id=job_id, technology=technology, v2_file_name=v2_file_name, v3_file_name=v3_file_name, project_title=project_title)
        self.jobs[job_id] = job
        self._save_jobs()
        return job

    def update_job_title(self, job_id: str, title: str) -> Optional[Job]:
        if job_id in self.jobs:
            self.jobs[job_id].project_title = title
            self._save_jobs()
            return self.jobs[job_id]
        return None

    def get_job(self, job_id: str) -> Optional[Job]:
        return self.jobs.get(job_id)

    def update_progress(self, job_id: str, stage: ProcessingStage, progress: float, message: str):
        if job_id in self.jobs:
            self.jobs[job_id].stage = stage
            self.jobs[job_id].progress = progress
            self.jobs[job_id].message = message
            if stage == ProcessingStage.DONE:
                self.jobs[job_id].status = JobStatus.COMPLETED
            self._save_jobs()

    def fail_job(self, job_id: str, error: str):
        if job_id in self.jobs:
            self.jobs[job_id].status = JobStatus.FAILED
            self.jobs[job_id].error = error
            self.jobs[job_id].message = f"Error: {error}"
            self._save_jobs()

    def delete_job(self, job_id: str):
        if job_id in self.jobs:
            del self.jobs[job_id]
            self._save_jobs()

    def list_jobs(self, limit: int = 50, technology: Optional[str] = None) -> List[Job]:
        """
        Returns a list of jobs sorted by creation time (descending).
        Optional filtering by technology.
        """
        all_jobs = list(self.jobs.values())
        
        # Filter by technology if provided
        if technology:
            all_jobs = [j for j in all_jobs if j.technology.upper() == technology.upper()]
            
        # Sort by created_at desc
        all_jobs.sort(key=lambda x: x.created_at, reverse=True)
        
        return all_jobs[:limit]

# Global instance
job_manager = JobManager()
