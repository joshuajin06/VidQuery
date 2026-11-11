import os
import threading

from fastembed import TextEmbedding

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Same model as the old HF Inference API version (identical 384-dim vectors,
# so existing pgvector rows stay valid), but run locally via fastembed's ONNX
# runtime -- no torch, so it fits the free-tier host, and no per-call credits.
# Cached inside the project so a build step can download it ahead of time:
#   python -c "from services.embeddings import get_model; get_model()"
CACHE_DIR = os.getenv(
  "FASTEMBED_CACHE_PATH",
  os.path.join(os.path.dirname(os.path.dirname(__file__)), ".fastembed_cache"),
)
# Embed long transcripts in small batches to keep peak memory low on the
# free-tier host's 512MB.
BATCH_SIZE = 16

_model = None
_model_lock = threading.Lock()


def get_model():
  # Loaded once and shared; the lock stops concurrent jobs from each loading
  # (and possibly downloading) their own copy.
  global _model
  with _model_lock:
    if _model is None:
      _model = TextEmbedding(MODEL_NAME, cache_dir=CACHE_DIR)
  return _model


def embed_texts(texts):
  # texts: list[str] — a batch of strings, e.g. [c["text"] for c in chunks].
  vectors = get_model().embed(texts, batch_size=BATCH_SIZE)
  return [vector.tolist() for vector in vectors]


def embed_text(text):
  return embed_texts([text])[0]
