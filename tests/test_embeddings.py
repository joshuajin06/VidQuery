import numpy as np
import pytest

import services.embeddings as embeddings_service
from services.embeddings import embed_text, embed_texts


class FakeModel:
    """Stand-in for fastembed's TextEmbedding: yields a deterministic numpy
    vector per text based on its length, so tests don't load the real model."""

    def __init__(self, captured_calls=None):
        self.calls = captured_calls if captured_calls is not None else []

    def embed(self, texts, batch_size):
        self.calls.append(list(texts))
        for t in texts:
            yield np.array([float(len(t)), 0.0, 1.0], dtype=np.float32)


@pytest.fixture
def fake_model(monkeypatch):
    model = FakeModel()
    monkeypatch.setattr(embeddings_service, "_model", model)
    return model


def test_embed_texts_returns_plain_lists(fake_model):
    result = embed_texts(["hi", "hello there"])

    assert isinstance(result, list)
    assert all(isinstance(vec, list) for vec in result)
    assert all(isinstance(x, float) for vec in result for x in vec)


def test_embed_texts_preserves_input_order_and_count(fake_model):
    result = embed_texts(["a", "bb", "ccc"])

    assert len(result) == 3
    assert [vec[0] for vec in result] == [1.0, 2.0, 3.0]  # length-based fake vector


def test_embed_texts_sends_all_inputs_in_one_call(fake_model):
    embed_texts(["first", "second"])

    assert fake_model.calls == [["first", "second"]]


def test_embed_text_returns_single_flat_vector(fake_model):
    result = embed_text("hello")

    assert isinstance(result, list)
    assert all(isinstance(x, float) for x in result)


def test_embed_text_matches_embed_texts_single_element(fake_model):
    assert embed_text("hello") == embed_texts(["hello"])[0]


def test_embed_texts_raises_on_model_error(monkeypatch):
    class FailingModel:
        def embed(self, texts, batch_size):
            raise RuntimeError("ONNX error")

    monkeypatch.setattr(embeddings_service, "_model", FailingModel())

    with pytest.raises(RuntimeError):
        embed_texts(["hi"])


def test_get_model_loads_once(monkeypatch):
    loads = []
    monkeypatch.setattr(embeddings_service, "_model", None)
    monkeypatch.setattr(
        embeddings_service,
        "TextEmbedding",
        lambda name, cache_dir: loads.append(name) or FakeModel(),
    )

    first = embeddings_service.get_model()
    second = embeddings_service.get_model()

    assert first is second
    assert loads == [embeddings_service.MODEL_NAME]
