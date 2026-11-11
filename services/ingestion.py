from services.embeddings import embed_texts
from services.jobs import JobStatus, update_job
from services.transcript import extract_video_id, fetch_transcript_chunks
from services.vector_store import delete_video_chunks, insert_chunks

from requests.exceptions import RequestException
from youtube_transcript_api import CouldNotRetrieveTranscript

from psycopg import Error



def run_ingest_job(job_id, url):
  update_job(job_id, status=JobStatus.FETCHING_TRANSCRIPT)

  try:
    chunks = fetch_transcript_chunks(url)
    if len(chunks) == 0:
      update_job(job_id, status=JobStatus.FAILED, error="No Transcript Found")
      return
  except ValueError as exc:
    update_job(job_id, status=JobStatus.FAILED, error=str(exc))
    return
  except CouldNotRetrieveTranscript:
    update_job(job_id, status=JobStatus.FAILED, error="Could Not Retrieve Transcript")
    return
  except RequestException:
    update_job(job_id, status=JobStatus.FAILED, error="Network error while fetching the transcript.")
    return

  update_job(job_id, status=JobStatus.EMBEDDING)
  try:
    embedded_txt = embed_texts([c["text"] for c in chunks])
  except Exception as exc:
    update_job(job_id, status=JobStatus.FAILED, error=f"Failed to generate embeddings ({type(exc).__name__})")
    return

  for embedding, chunk in zip(embedded_txt, chunks):
    chunk["embedding"] = embedding

  update_job(job_id, status=JobStatus.INDEXING)

  try:
    video_id = extract_video_id(url)
    delete_video_chunks(video_id)
    insert_chunks(video_id, chunks)
  except Error as exc:
    update_job(job_id, status=JobStatus.FAILED, error="Failed to save video to database")
  update_job(job_id, status=JobStatus.DONE)


