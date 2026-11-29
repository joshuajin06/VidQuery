from services.summarizer import FORMATTING_RULES, _complete

GENERATION_PROMPT = (
  "You answer questions about a YouTube video using only the transcript "
  "excerpts provided below. Each excerpt is labeled with its timestamp in "
  "[MM:SS] format. Cite your sources inline: put the excerpt's timestamp in "
  "the same [MM:SS] format directly after the sentence or claim it supports, "
  "one timestamp per bracket, and don't collect citations at the end. "
  "If the excerpts don't contain enough information to answer, say so — do "
  "not use outside knowledge. "
  + FORMATTING_RULES
)

NO_CONTEXT_ANSWER = "I don't have any indexed transcript content to answer that from."


def _label(c, timestamped):
  return f"[{_format_timestamp(c['start'])}]" if timestamped else f"Part {int(c['start'] + 1)}"

def _format_timestamp(seconds):
  minutes, secs = divmod(int(seconds), 60)
  return f"{minutes:02d}:{secs:02d}"


def _format_chunks(chunks, timestamped):
  return "\n\n".join(
    f"{_label(c, timestamped)} {c['text']}" for c in chunks
  )


def answer_question(question, chunks, timestamped):
  if not chunks:
    return NO_CONTEXT_ANSWER
  user_content = f"Transcript Contents:\n{_format_chunks(chunks, timestamped)}\n\nQuestion: {question}"
  return _complete(GENERATION_PROMPT, user_content)
