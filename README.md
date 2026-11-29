# VidQuery

**[Live demo →](https://joshuajin06.github.io/VidQuery/)**

VidQuery takes a YouTube video and turns it into an AI-generated summary you can then ask questions about. Paste a URL, or paste a transcript directly, and get back a concise, coherent summary with live progress as it works — then chat with the content and get answers that cite exactly where in the video (or transcript) they came from. Under the hood it's a full RAG (retrieval-augmented generation) pipeline: every transcript is chunked, embedded, and stored in a vector database, and each chat question is answered from the most relevant chunks.

It's a solo full-stack project — FastAPI backend, vanilla JS frontend, an LLM pipeline, a vector database, and a from-scratch deployment onto entirely free-tier infrastructure — built to be genuinely useful, not a tutorial clone.

## What it does

- **Paste a YouTube URL** → the backend fetches the transcript, summarizes it via an LLM, and streams progress back to the UI in real time.
- **Long videos are handled properly.** Transcripts over ~20K characters are automatically split into overlapping chunks, summarized in a map-reduce pass, and merged into one coherent summary — so a 90-minute keynote doesn't get truncated or produce a shallow result the way a naive single-prompt approach would. Chunks are sized to fit the LLM provider's free-tier tokens-per-minute limit.
- **Paste a transcript directly**, no URL required — the same summarization pipeline runs on raw pasted text, decoupling the AI pipeline from any single upstream data source.
- **Chat with citations.** Ask a question about the video and get an answer grounded only in the transcript, with inline citations:
  - for YouTube videos, `[MM:SS]` timestamps that link to that exact moment in the video;
  - for pasted transcripts, `[Part N]` labels pointing at the section of the text the answer came from.
- **Try an example** — a curated set of real, pre-captured transcripts (spanning a 19-second clip to a 92-minute keynote) let anyone see the full pipeline work instantly, including the multi-chunk summarization path and chat, without depending on a live fetch.
- **Demo page** — a separate page with a walkthrough video of the app in use.

## Why this project is worth a second look

A lot of "AI wrapper" projects stop at calling an LLM API. This one required solving real production problems along the way:

- **Diagnosed a live production issue down to the network layer.** After deploying, transcript fetching started failing in the cloud but not locally. Rather than guessing, I reproduced the failure from the deployed environment, cross-tested from a different network, and traced it to YouTube's cloud-IP/bot-detection measures — a known, actively-evolving arms race with no reliable free fix as of 2026. Instead of burning time chasing an unwinnable fight, I redesigned around it: a transcript-paste mode that decouples the actual value (summarization + RAG) from the fragile part (scraping), plus pre-verified example content so the app always has a reliable demo path.
- **Found and fixed a silent retrieval bug in the vector search.** Chat was failing to answer specific questions (prices, speeds) even though the answers were in the transcript. Measured retrieval directly against the database and found the `ivfflat` approximate index was probing 1 of 100 lists *before* the per-video filter — returning 0–5 often-irrelevant chunks instead of the true top matches. At this data scale exact cosine search is effectively free, so I replaced the vector index with a plain `video_id` index; the correct chunks went from missing entirely to ranking #1 and #2.
- **Found and fixed a subtle pgvector bootstrap bug.** A brand-new Postgres database crashed on every deploy with `vector type not found in the database` — a chicken-and-egg problem where the code tried to register the `vector` type before the extension that defines it had been created. Worked locally (the dev database already had the extension from prior runs) but broke on a fresh production database. Traced it from a raw stack trace to the exact line, fixed it, and caught a test-suite regression the fix introduced along the way.
- **Iterated the embedding pipeline against real constraints.** The original version loaded `torch` + `transformers` + `sentence-transformers` — over 1.2GB, well past what free-tier hosts allow. Moving to a hosted inference API fixed the footprint but hit that provider's free-tier rate limits. The current version runs the same `all-MiniLM-L6-v2` model locally through ONNX Runtime (`fastembed`): no torch, no API key, no rate limits, and identical 384-dim vectors, so existing rows in the database stayed valid through every swap.
- **Debugged infrastructure issues empirically, not by guessing.** A GitHub Pages deploy kept serving the README instead of the app — traced it via the GitHub API to a config flag silently still pointing at the legacy branch-deploy pipeline despite the Actions workflow reporting success. A monitoring integration returned 405s — reproduced it with `curl -I`, found the route only accepted `GET`, not `HEAD`, and fixed it.
- **Verified the frontend without a browser in the loop.** When no browser automation was available, built a real headless-DOM test harness (jsdom) that injects the actual shipped JS files and simulates real clicks and a real network round-trip against the live backend — rather than shipping UI changes on faith.
- **Deployed a full multi-service stack at $0/month by design**, not by accident: Render (backend), Neon (Postgres + pgvector), Groq (LLM inference), and GitHub Pages (frontend) — each chosen deliberately, with real tradeoffs (cold starts, compute-hour budgets, rate limits) understood and worked around rather than ignored.

## Architecture

| Layer | Technology | Notes |
|---|---|---|
| Frontend | Vanilla HTML/CSS/JS | No framework/build step — deployed as a static site |
| Backend | FastAPI | Async job pattern: POST kicks off a background job, GET polls status/progress |
| Transcript fetch | `youtube-transcript-api` | No official API key needed; optional Webshare proxy for cloud hosts |
| Summarization + chat | Groq (`openai/gpt-oss-120b`) via the `openai` SDK | Groq exposes an OpenAI-compatible API; map-reduce chunking for long transcripts |
| Embeddings | `fastembed` (`all-MiniLM-L6-v2`, ONNX) | Runs locally, no API key; model (~90MB) downloads once on first startup |
| Vector storage | Postgres + pgvector (Neon in prod, Docker locally) | Exact cosine search over chunks, filtered by video / transcript ID |
| Hosting | Render (API) · GitHub Pages (frontend) | Both free tier; kept warm via scheduled health-check pings |
| CI/CD | GitHub Actions | Auto-deploys the frontend to Pages on every push to `frontend/` |

### How chat works

1. **Index** — when a video or transcript loads, the frontend starts an indexing job:
   - YouTube URL → `POST /index`: the transcript is split into ~45-second windows with their real timestamps, and stored under the video ID.
   - Pasted transcript → `POST /index/text`: the text is split into ~110-word chunks (20-word overlap) and stored under a `doc_id` — a hash of the text, so re-pasting the same transcript replaces its rows instead of duplicating them.
2. **Embed and store** — every chunk is embedded locally and written to pgvector.
3. **Ask** — `POST /chat` with either `url` or `doc_id` (exactly one) plus a `question`. The question is embedded, the 8 closest chunks are retrieved by cosine distance, and the LLM answers using only those chunks, citing them inline.

### API

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/summarize` | Start summarizing a YouTube URL → `{ job_id }` |
| `POST` | `/summarize/text` | Start summarizing a pasted transcript → `{ job_id }` |
| `GET` | `/summarize/{job_id}` | Poll status, progress, and the finished summary |
| `POST` | `/index` | Start indexing a YouTube URL for chat → `{ job_id }` |
| `POST` | `/index/text` | Start indexing a pasted transcript for chat → `{ job_id, doc_id }` |
| `GET` | `/index/{job_id}` | Poll indexing status |
| `POST` | `/chat` | Ask a question → `{ answer, citations }` |
| `POST` | `/query` | Raw retrieval only (no LLM) → `{ chunks }` — useful for debugging search |

Interactive docs are at `http://localhost:8000/docs` while the backend is running.

## Setup

Requires **Python 3.11**, **Docker** (for local Postgres), and a free **Groq** API key.

**1. Create and activate the virtual environment**
```bash
python -m venv .venv
source .venv/bin/activate
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```
This includes `pytest` for the test suite. No PyTorch is required — embeddings run on ONNX Runtime, which `fastembed` pulls in.

**3. Start Postgres with pgvector**
```bash
docker compose up -d
```
This runs `pgvector/pgvector:pg16` on `localhost:5432`. The app creates the `vector` extension, table, and indexes itself on startup.

**4. Create a `.env` file in the project root**
```
GROQ_API_KEY=your_groq_key

# Optional — defaults to the Docker database from docker-compose.yml
DATABASE_URL=postgresql://ytsummarizer:ytsummarizer@localhost:5432/ytsummarizer

# Optional — only needed when transcript fetching is blocked (e.g. on cloud hosts)
WEBSHARE_PROXY_USERNAME=
WEBSHARE_PROXY_PASSWORD=
```

Get a free Groq key at [console.groq.com](https://console.groq.com); usage and per-model rate limits are under the console's Usage and Limits pages. In production, `DATABASE_URL` points at a free [Neon](https://neon.tech) project with the `pgvector` extension enabled.

## Running the App

**Start the backend:**
```bash
source .venv/bin/activate
uvicorn main:app --reload
```
The first startup downloads the embedding model into `.fastembed_cache/` (set `FASTEMBED_CACHE_PATH` to change where); later startups load it from disk.

**Start the frontend:**

Open `frontend/index.html` directly in your browser, or serve it locally — it's a static site with no build step:
```bash
cd frontend && python -m http.server 5500
```
Then visit `http://localhost:5500`. The frontend talks to `http://localhost:8000` when served from `localhost` or opened as a file, and to the deployed backend otherwise. Serve it (rather than opening the file) if the embedded YouTube video on the demo page won't play.

## Testing

There are three layers of tests.

### 1. Backend unit + API tests (pytest) — the default

```bash
source .venv/bin/activate
pytest
```

These are fast (about a second) and fully offline: the LLM, embedding model, YouTube, and database are all stubbed with `monkeypatch`, and API routes are exercised through FastAPI's `TestClient` (`tests/conftest.py` provides the `client` fixture). **Postgres and a Groq key are not needed.**

| File | Covers |
|---|---|
| `test_api.py`, `test_summarize_text.py` | Summarize jobs for URLs and pasted text — job lifecycle, progress, error mapping, request validation, CORS |
| `test_summarizer.py` | Chunk splitting and the map-reduce summarization path |
| `test_transcript.py` | Video ID extraction, timestamped chunking, plain-text chunking (`chunk_plain_text`), transcript caching |
| `test_ingestion.py` | Indexing jobs for URLs and pasted text, `doc_id` generation, failure handling, `POST /index/text` |
| `test_embeddings.py` | Local embedding model loading and batching |
| `test_vector_store.py` | Schema setup and the SQL sent for insert / delete / search |
| `test_retrieval.py` | Embedding the question and searching by source ID |
| `test_generation.py` | Prompt construction — `[MM:SS]` labels for videos, `[Part N]` for pasted text |
| `test_chat_api.py`, `test_query_api.py` | `/chat` and `/query` with `url` or `doc_id`, and the exactly-one-source validation |
| `test_jobs.py` | The in-memory job store |

Useful variations:
```bash
pytest tests/test_chat_api.py                 # one file
pytest tests/test_chat_api.py::test_doc_chat_retrieves_by_doc_id_without_timestamps   # one test
pytest -k plain_text                          # tests whose name matches
pytest -x                                     # stop at the first failure
pytest -v                                     # list every test name
```

**Conventions** when adding tests: patch a dependency where it is *used*, not where it's defined (e.g. `monkeypatch.setattr(chat_router, "retrieve", ...)`, not `services.retrieval.retrieve`), and call background-job workers like `run_ingest_text_job` directly to test them without HTTP. `TestClient` runs `BackgroundTasks` before returning, so a `POST` followed by a `GET` on the job sees the finished result.

### 2. Live end-to-end tests (pytest, opt-in)

```bash
pytest -m e2e
```

Tests marked `e2e` hit the real YouTube transcript service and the real Groq API, so they're excluded from the default run (see `pytest.ini`). They need a working `GROQ_API_KEY`, network access, and may flake if YouTube rate-limits transcript requests.

### 3. Frontend browser tests (Playwright)

```bash
cd e2e
npm install
npx playwright install chromium   # first time only
npx playwright test
```

These load `frontend/index.html` in headless Chromium and stub the backend with `page.route()`, so the backend doesn't need to be running.

### Manual API testing with curl

With the backend and Postgres running:
```bash
# index a pasted transcript for chat
curl -s -X POST localhost:8000/index/text -H 'Content-Type: application/json' \
  -d '{"transcript": "The finished mower hit a top speed of twenty three miles per hour."}'
# -> {"job_id": "...", "doc_id": "txt_..."}

curl -s localhost:8000/index/<job_id>          # poll until "status": "done"

curl -s -X POST localhost:8000/chat -H 'Content-Type: application/json' \
  -d '{"doc_id": "txt_...", "question": "What was the top speed?"}'
```

## Future additions

- **Timestamps for pasted transcripts** — detect the `0:00`-style lines in transcripts copied from YouTube's "Show transcript" panel and build real timestamped chunks, so pasted text gets clickable citations too.
- **Video-to-video comparison** — surface similarities and differences across multiple summarized videos using the same embedding space.
- **Resilient live fetching** — revisit YouTube's anti-bot measures as the ecosystem's workarounds mature, so cloud-hosted live fetching can be re-enabled without relying on a paid proxy.
