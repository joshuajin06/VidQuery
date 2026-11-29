import psycopg
import pytest

import routers.ingest as ingest_router
import services.ingestion as ingestion_service
from services.ingestion import make_doc_id, run_ingest_job, run_ingest_text_job
from services.jobs import JobStatus, create_job, get_job

FRONTEND_ORIGIN = "http://localhost:5500"
VALID_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
TRANSCRIPT = "the stock mower only does four miles per hour " * 30  # ~300 words -> 3 chunks


@pytest.fixture
def store(monkeypatch):
    """Stub out embeddings and the database; record what would be written."""
    calls = {"deleted": [], "inserted": []}

    monkeypatch.setattr(
        ingestion_service, "embed_texts", lambda texts: [[float(i)] * 3 for i in range(len(texts))]
    )
    monkeypatch.setattr(
        ingestion_service, "delete_video_chunks", lambda source_id: calls["deleted"].append(source_id)
    )
    monkeypatch.setattr(
        ingestion_service,
        "insert_chunks",
        lambda source_id, chunks: calls["inserted"].append((source_id, chunks)),
    )
    return calls


# --- make_doc_id ---

def test_doc_id_is_prefixed_and_fixed_length():
    doc_id = make_doc_id("some transcript")

    assert doc_id.startswith("txt_")
    assert len(doc_id) == len("txt_") + 16


def test_doc_id_is_deterministic_so_reindexing_replaces_rows():
    assert make_doc_id("same text") == make_doc_id("same text")


def test_doc_id_differs_for_different_text():
    assert make_doc_id("transcript one") != make_doc_id("transcript two")


def test_doc_id_cannot_collide_with_a_youtube_video_id():
    # YouTube IDs are exactly 11 chars; doc IDs are 20
    assert len(make_doc_id("x")) != 11


# --- run_ingest_text_job: the worker, tested directly ---

def test_text_job_stores_chunks_under_doc_id_and_marks_done(store):
    job = create_job()
    doc_id = make_doc_id(TRANSCRIPT)

    run_ingest_text_job(job.id, doc_id, TRANSCRIPT)

    assert get_job(job.id).status == JobStatus.DONE
    assert store["deleted"] == [doc_id]
    [(source_id, chunks)] = store["inserted"]
    assert source_id == doc_id
    assert len(chunks) == 3


def test_text_job_attaches_an_embedding_to_every_chunk(store):
    job = create_job()

    run_ingest_text_job(job.id, "txt_doc", TRANSCRIPT)

    [(_, chunks)] = store["inserted"]
    assert [c["embedding"] for c in chunks] == [[0.0] * 3, [1.0] * 3, [2.0] * 3]
    assert [c["start"] for c in chunks] == [0.0, 1.0, 2.0]


def test_text_job_deletes_old_rows_before_inserting(monkeypatch, store):
    order = []
    monkeypatch.setattr(ingestion_service, "delete_video_chunks", lambda source_id: order.append("delete"))
    monkeypatch.setattr(ingestion_service, "insert_chunks", lambda source_id, chunks: order.append("insert"))
    job = create_job()

    run_ingest_text_job(job.id, "txt_doc", TRANSCRIPT)

    assert order == ["delete", "insert"]


def test_text_job_with_blank_transcript_fails_without_touching_db(store):
    job = create_job()

    run_ingest_text_job(job.id, "txt_doc", "   ")

    result = get_job(job.id)
    assert result.status == JobStatus.FAILED
    assert result.error
    assert store == {"deleted": [], "inserted": []}


def test_text_job_records_embedding_failure_as_failed(monkeypatch, store):
    def boom(texts):
        raise RuntimeError("model not loaded")

    monkeypatch.setattr(ingestion_service, "embed_texts", boom)
    job = create_job()

    run_ingest_text_job(job.id, "txt_doc", TRANSCRIPT)

    result = get_job(job.id)
    assert result.status == JobStatus.FAILED
    assert "embeddings" in result.error
    assert store["inserted"] == []


def test_text_job_records_database_failure_as_failed(monkeypatch, store):
    def boom(source_id, chunks):
        raise psycopg.Error("connection refused")

    monkeypatch.setattr(ingestion_service, "insert_chunks", boom)
    job = create_job()

    run_ingest_text_job(job.id, "txt_doc", TRANSCRIPT)

    # must stay FAILED -- not be overwritten with DONE, or the frontend would
    # enable chat for a transcript that was never saved
    result = get_job(job.id)
    assert result.status == JobStatus.FAILED
    assert "database" in result.error


# --- run_ingest_job (URL) still stores under the video ID ---

def test_url_job_stores_chunks_under_video_id(monkeypatch, store):
    chunks = [{"text": "a chunk", "start": 0.0, "end": 45.0}]
    monkeypatch.setattr(ingestion_service, "fetch_transcript_chunks", lambda url: chunks)
    job = create_job()

    run_ingest_job(job.id, VALID_URL)

    assert get_job(job.id).status == JobStatus.DONE
    assert store["deleted"] == ["dQw4w9WgXcQ"]
    assert store["inserted"][0][0] == "dQw4w9WgXcQ"


# --- POST /index/text ---

def test_post_index_text_returns_202_with_job_and_doc_id(client, store):
    response = client.post("/index/text", json={"transcript": TRANSCRIPT})

    assert response.status_code == 202
    body = response.json()
    assert body["job_id"]
    assert body["doc_id"] == make_doc_id(TRANSCRIPT)


def test_post_index_text_job_completes_via_background_task(client, store):
    # TestClient runs background tasks before returning the response
    job_id = client.post("/index/text", json={"transcript": TRANSCRIPT}).json()["job_id"]

    response = client.get(f"/index/{job_id}")

    assert response.status_code == 200
    assert response.json()["status"] == "done"
    assert store["inserted"][0][0] == make_doc_id(TRANSCRIPT)


def test_post_index_text_same_transcript_gives_same_doc_id(client, store):
    first = client.post("/index/text", json={"transcript": TRANSCRIPT}).json()
    second = client.post("/index/text", json={"transcript": TRANSCRIPT}).json()

    assert first["doc_id"] == second["doc_id"]
    assert first["job_id"] != second["job_id"]


def test_post_index_text_missing_transcript_returns_422(client):
    assert client.post("/index/text", json={}).status_code == 422


def test_post_index_text_empty_transcript_returns_422(client):
    assert client.post("/index/text", json={"transcript": ""}).status_code == 422


def test_post_index_text_non_string_transcript_returns_422(client):
    assert client.post("/index/text", json={"transcript": 123}).status_code == 422


def test_cors_header_on_index_text_post(client, store):
    response = client.post(
        "/index/text", json={"transcript": TRANSCRIPT}, headers={"Origin": FRONTEND_ORIGIN}
    )
    assert response.headers["access-control-allow-origin"] == FRONTEND_ORIGIN


def test_ingest_router_wires_the_text_worker():
    # guards against the route accidentally scheduling the URL worker
    assert ingest_router.run_ingest_text_job is run_ingest_text_job
