import routers.chat as chat_router

VALID_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
VIDEO_ID = "dQw4w9WgXcQ"
DOC_ID = "txt_0123456789abcdef"


def stub_chat_deps(monkeypatch, chunks=None, answer="a generated answer"):
    calls = {}

    def fake_retrieve(source_id, question, top_k=8):
        calls["retrieve"] = (source_id, question)
        return chunks if chunks is not None else []

    def fake_answer_question(question, passed_chunks, timestamped=True):
        calls["answer_question"] = (question, passed_chunks, timestamped)
        return answer

    monkeypatch.setattr(chat_router, "retrieve", fake_retrieve)
    monkeypatch.setattr(chat_router, "answer_question", fake_answer_question)
    return calls


# --- POST /chat with a YouTube URL ---

def test_post_returns_200_with_answer_and_citations(client, monkeypatch):
    chunks = [{"text": "a chunk", "start": 0.0, "end": 1.5, "distance": 0.12}]
    stub_chat_deps(monkeypatch, chunks=chunks, answer="cells make energy [00:00]")

    response = client.post("/chat", json={"url": VALID_URL, "question": "what happens?"})

    assert response.status_code == 200
    assert response.json() == {"answer": "cells make energy [00:00]", "citations": chunks}


def test_url_chat_retrieves_by_video_id_with_timestamps(client, monkeypatch):
    calls = stub_chat_deps(monkeypatch)

    client.post("/chat", json={"url": VALID_URL, "question": "what happens?"})

    assert calls["retrieve"] == (VIDEO_ID, "what happens?")
    assert calls["answer_question"][2] is True


def test_post_returns_empty_citations_when_no_matches(client, monkeypatch):
    stub_chat_deps(
        monkeypatch,
        chunks=[],
        answer="I don't have any indexed transcript content to answer that from.",
    )

    response = client.post("/chat", json={"url": VALID_URL, "question": "what happens?"})

    assert response.status_code == 200
    assert response.json()["citations"] == []


def test_post_returns_400_on_malformed_url(client, monkeypatch):
    # the router extracts the video ID itself, so a bad URL fails before retrieval
    calls = stub_chat_deps(monkeypatch)

    response = client.post("/chat", json={"url": "not a video url", "question": "what happens?"})

    assert response.status_code == 400
    assert "video ID" in response.json()["detail"]
    assert "retrieve" not in calls


# --- POST /chat with a pasted-transcript doc_id ---

def test_doc_chat_returns_200_with_answer_and_citations(client, monkeypatch):
    chunks = [{"text": "a chunk", "start": 2.0, "end": 2.0, "distance": 0.12}]
    stub_chat_deps(monkeypatch, chunks=chunks, answer="it hit 23 mph [Part 3]")

    response = client.post("/chat", json={"doc_id": DOC_ID, "question": "top speed?"})

    assert response.status_code == 200
    assert response.json() == {"answer": "it hit 23 mph [Part 3]", "citations": chunks}


def test_doc_chat_retrieves_by_doc_id_without_timestamps(client, monkeypatch):
    calls = stub_chat_deps(monkeypatch)

    client.post("/chat", json={"doc_id": DOC_ID, "question": "top speed?"})

    assert calls["retrieve"] == (DOC_ID, "top speed?")
    assert calls["answer_question"][2] is False


# --- request validation ---

def test_missing_question_field_returns_422(client):
    response = client.post("/chat", json={"url": VALID_URL})
    assert response.status_code == 422


def test_empty_question_returns_422(client):
    response = client.post("/chat", json={"url": VALID_URL, "question": ""})
    assert response.status_code == 422


def test_neither_url_nor_doc_id_returns_422(client):
    response = client.post("/chat", json={"question": "what happens?"})
    assert response.status_code == 422


def test_both_url_and_doc_id_returns_422(client, monkeypatch):
    calls = stub_chat_deps(monkeypatch)

    response = client.post(
        "/chat", json={"url": VALID_URL, "doc_id": DOC_ID, "question": "what happens?"}
    )

    assert response.status_code == 422
    assert "exactly one of url or doc_id" in response.text
    assert calls == {}


# --- CORS ---

def test_cors_header_on_post(client, monkeypatch):
    stub_chat_deps(monkeypatch, chunks=[])
    response = client.post(
        "/chat",
        json={"url": VALID_URL, "question": "what happens?"},
        headers={"Origin": "http://localhost:5500"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5500"
