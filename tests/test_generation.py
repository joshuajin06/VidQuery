import services.generation as generation_service
from services.generation import NO_CONTEXT_ANSWER, answer_question

# Video chunks: start/end are real timestamps in seconds.
CHUNKS = [
    {"text": "the mitochondria is the powerhouse of the cell", "start": 12.0, "end": 15.0, "distance": 0.05},
    {"text": "it produces ATP through respiration", "start": 90.0, "end": 93.0, "distance": 0.11},
]

# Pasted-transcript chunks: start/end hold the 0-based part index.
TEXT_CHUNKS = [
    {"text": "the stock mower only does four miles per hour", "start": 0.0, "end": 0.0, "distance": 0.05},
    {"text": "the finished mower hit twenty three miles per hour", "start": 2.0, "end": 2.0, "distance": 0.08},
]


def stub_complete(monkeypatch, response="a generated answer"):
    calls = {}

    def fake_complete(system_prompt, user_content):
        calls["system_prompt"] = system_prompt
        calls["user_content"] = user_content
        return response

    monkeypatch.setattr(generation_service, "_complete", fake_complete)
    return calls


# --- shared behavior ---

def test_answer_question_returns_llm_response(monkeypatch):
    stub_complete(monkeypatch, response="cells make energy [00:12]")

    result = answer_question("what does the mitochondria do?", CHUNKS, True)

    assert result == "cells make energy [00:12]"


def test_answer_question_includes_question_in_prompt(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("what does the mitochondria do?", CHUNKS, True)

    assert "what does the mitochondria do?" in calls["user_content"]


def test_answer_question_includes_chunk_text(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", CHUNKS, True)

    assert "the mitochondria is the powerhouse of the cell" in calls["user_content"]
    assert "it produces ATP through respiration" in calls["user_content"]


def test_answer_question_returns_fallback_when_no_chunks(monkeypatch):
    calls = stub_complete(monkeypatch)

    assert answer_question("a question", [], True) == NO_CONTEXT_ANSWER
    assert answer_question("a question", [], False) == NO_CONTEXT_ANSWER
    assert calls == {}


# --- timestamped (YouTube video) ---

def test_timestamped_formats_labels_as_mmss(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", CHUNKS, True)

    assert "[00:12]" in calls["user_content"]
    assert "[01:30]" in calls["user_content"]
    assert "Part" not in calls["user_content"]


def test_timestamped_prompt_asks_for_mmss_citations(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", CHUNKS, True)

    assert "[MM:SS]" in calls["system_prompt"]


# --- plain text (pasted transcript) ---

def test_plain_text_labels_chunks_as_one_based_parts(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", TEXT_CHUNKS, False)

    assert "[Part 1] the stock mower only does four miles per hour" in calls["user_content"]
    assert "[Part 3] the finished mower hit twenty three miles per hour" in calls["user_content"]


def test_plain_text_never_shows_fake_timestamps(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", TEXT_CHUNKS, False)

    # part indexes must not be rendered as if they were seconds
    assert "[00:00]" not in calls["user_content"]
    assert "[00:02]" not in calls["user_content"]


def test_plain_text_prompt_asks_for_part_citations(monkeypatch):
    calls = stub_complete(monkeypatch)

    answer_question("a question", TEXT_CHUNKS, False)

    assert "[Part" in calls["system_prompt"]
    assert "[MM:SS]" not in calls["system_prompt"]
