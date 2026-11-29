import services.retrieval as retrieval_service
from services.retrieval import retrieve

# retrieve() takes a source ID -- a YouTube video ID or a pasted-transcript
# doc ID -- and leaves URL parsing to the routers.
VIDEO_ID = "dQw4w9WgXcQ"
DOC_ID = "txt_0123456789abcdef"


def stub_services(monkeypatch, embedding=None, results=None):
    calls = {}

    def fake_embed_text(text):
        calls["embed_text"] = text
        return embedding if embedding is not None else [0.1, 0.2, 0.3]

    def fake_search(source_id, query_embedding, top_k=8):
        calls["search"] = (source_id, query_embedding, top_k)
        return results if results is not None else []

    monkeypatch.setattr(retrieval_service, "embed_text", fake_embed_text)
    monkeypatch.setattr(retrieval_service, "search", fake_search)
    return calls


def test_retrieve_embeds_the_question(monkeypatch):
    calls = stub_services(monkeypatch)

    retrieve(VIDEO_ID, "what is this video about?")

    assert calls["embed_text"] == "what is this video about?"


def test_retrieve_searches_with_source_id_and_embedding(monkeypatch):
    calls = stub_services(monkeypatch, embedding=[0.4, 0.5])

    retrieve(VIDEO_ID, "a question", top_k=3)

    source_id, query_embedding, top_k = calls["search"]
    assert source_id == VIDEO_ID
    assert query_embedding == [0.4, 0.5]
    assert top_k == 3


def test_retrieve_passes_doc_id_through_unchanged(monkeypatch):
    calls = stub_services(monkeypatch)

    retrieve(DOC_ID, "a question")

    assert calls["search"][0] == DOC_ID


def test_retrieve_defaults_top_k_to_eight(monkeypatch):
    calls = stub_services(monkeypatch)

    retrieve(VIDEO_ID, "a question")

    assert calls["search"][2] == 8


def test_retrieve_returns_search_results(monkeypatch):
    matches = [{"text": "a chunk", "start": 0.0, "end": 1.5, "distance": 0.12}]
    stub_services(monkeypatch, results=matches)

    assert retrieve(VIDEO_ID, "a question") == matches
