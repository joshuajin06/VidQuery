from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, HTTPException

from models.schemas import IndexRequest, JobCreatedResponse, JobStatusResponse, IndexTextResponse, SummarizeTextRequest
from services.ingestion import run_ingest_job, run_ingest_text_job
from services.jobs import create_job, get_job
from services.ingestion import make_doc_id

router = APIRouter()

@router.post("/index/text", response_model=IndexTextResponse, status_code=202)
def index_text(request: SummarizeTextRequest, background_tasks: BackgroundTasks):
    job = create_job()
    doc_id = make_doc_id(request.transcript)
    background_tasks.add_task(run_ingest_text_job, job.id, doc_id, request.transcript)
    return IndexTextResponse(job_id=job.id, doc_id=doc_id)


@router.post("/index", response_model=JobCreatedResponse, status_code=202)
def index(request: IndexRequest, background_tasks: BackgroundTasks):
    job = create_job()
    background_tasks.add_task(run_ingest_job, job.id, request.url)
    return JobCreatedResponse(job_id=job.id)


@router.get("/index/{job_id}", response_model=JobStatusResponse)
def get_index_status(job_id: str):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job Not Found")

    return JobStatusResponse(**asdict(job))
