from dataclasses import asdict

from fastapi import APIRouter, BackgroundTasks, HTTPException
from openai import OpenAIError
from requests.exceptions import RequestException
from youtube_transcript_api import CouldNotRetrieveTranscript
from youtube_transcript_api._errors import (
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)

from models.schemas import (
    JobCreatedResponse,
    JobStatusResponse,
    SummarizeRequest,
    SummarizeTextRequest,
)
from services.jobs import JobStatus, create_job, get_job, update_job
from services.summarizer import summarize_text
from services.transcript import fetch_transcript

router = APIRouter()


def _summarize_and_finish(job_id: str, transcript: str) -> None:
    update_job(job_id, status=JobStatus.SUMMARIZING)

    on_progress = lambda cur, total: update_job(job_id, status=JobStatus.SUMMARIZING_CHUNK, progress_current=cur, progress_total=total)
    try:
        summary = summarize_text(transcript, on_progress)
    except OpenAIError as exc:
        update_job(job_id, status=JobStatus.FAILED, error=f"{type(exc).__name__}: {exc}")
        return

    update_job(job_id, status=JobStatus.DONE, summary=summary)


def run_summarize_job(job_id: str, url: str) -> None:
    update_job(job_id, status=JobStatus.FETCHING_TRANSCRIPT)
    try:
        transcript = fetch_transcript(url)
    except ValueError as exc:
        update_job(job_id, status=JobStatus.FAILED, error=str(exc))
        return
    except RequestBlocked:
        update_job(
            job_id,
            status=JobStatus.FAILED,
            error="YouTube is blocking transcript requests from this server's IP address.",
        )
        return
    except TranscriptsDisabled:
        update_job(job_id, status=JobStatus.FAILED, error="Transcripts are disabled for this video.")
        return
    except VideoUnavailable:
        update_job(job_id, status=JobStatus.FAILED, error="This video is unavailable.")
        return
    except CouldNotRetrieveTranscript:
        update_job(job_id, status=JobStatus.FAILED, error="Could Not Retrieve Transcript")
        return
    except RequestException:
        update_job(job_id, status=JobStatus.FAILED, error="Network error while fetching the transcript.")
        return

    _summarize_and_finish(job_id, transcript)


def run_summarize_text_job(job_id: str, transcript: str) -> None:
    _summarize_and_finish(job_id, transcript)








@router.post("/summarize", response_model=JobCreatedResponse, status_code=202)
def summarize(request: SummarizeRequest, background_tasks: BackgroundTasks):
    job = create_job()
    background_tasks.add_task(run_summarize_job, job.id, request.url)
    return JobCreatedResponse(job_id=job.id)


@router.post("/summarize/text", response_model=JobCreatedResponse, status_code=202)
def summarize_from_text(request: SummarizeTextRequest, background_tasks: BackgroundTasks):
    job = create_job()
    background_tasks.add_task(run_summarize_text_job, job.id, request.transcript)
    return JobCreatedResponse(job_id=job.id)


@router.get("/summarize/{job_id}", response_model=JobStatusResponse)
def get_summarize_status(job_id: str):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail = "Job Not Found")
    
    return JobStatusResponse(**asdict(job))


