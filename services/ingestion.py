from services.embeddings import embed_texts
from services.jobs import JobStatus, update_job
from services.transcript import extract_video_id, fetch_transcript_chunks, chunk_plain_text
from services.vector_store import delete_video_chunks, insert_chunks

from requests.exceptions import RequestException
from youtube_transcript_api import CouldNotRetrieveTranscript

from psycopg import Error

import hashlib

def make_doc_id(transcript):
  return "txt_" + hashlib.sha256(transcript.encode()).hexdigest()[:16]



def embed_and_store(job_id, source_id, chunks):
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
    delete_video_chunks(source_id)
    insert_chunks(source_id, chunks)
  except Error as exc:
    update_job(job_id, status=JobStatus.FAILED, error="Failed to save video/transcript to database")
    return
  update_job(job_id, status=JobStatus.DONE)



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
  
  embed_and_store(job_id, extract_video_id(url), chunks)



def run_ingest_text_job(job_id, doc_id, transcript):
  chunks = chunk_plain_text(transcript)

  if not chunks:
    update_job(job_id, status=JobStatus.FAILED, error="No Transcript Found")
    return

  embed_and_store(job_id, doc_id, chunks)

