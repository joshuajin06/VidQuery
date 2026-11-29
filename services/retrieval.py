from services.embeddings import embed_text
from services.transcript import extract_video_id
from services.vector_store import search


def retrieve(source_id, question, top_k=8):
  return search(source_id, embed_text(question), top_k)
