# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Project

The project is fully containerized. All three services must run together.

```bash
# Start all services (Redis + FastAPI + Celery worker)
docker compose up --build

# Stop all services
docker compose down

# Restart only the API after a code change (no rebuild needed — code is bind-mounted)
docker restart rag-fastapi
```

The UI is served at **http://localhost:8000** by FastAPI itself (root route returns `index.html`).

## Environment Variables

A `.env` file in the project root is required with these three keys:

```
PINECONE_API_KEY=
GROQ_API_KEY=
SARVAM_API_KEY=
```

All three services load this file via `python-dotenv`. The Pinecone index name `"voice-rag"` is hardcoded in both `api/retriever.py` and `worker/embedder.py`.

## Architecture: Two Decoupled Pipelines

### Ingestion Pipeline (upload → Pinecone)
1. `POST /upload` saves the PDF to `./local_storage/` and creates a `Document` row in SQLite (status: `processing`)
2. It immediately dispatches a Celery task via `.delay()` — the HTTP response returns before embedding starts
3. `worker/tasks.py` → `worker/embedder.py`: PyMuPDF extracts text → sliding-window chunker (`worker/utils.py`) splits into ~1000-char chunks with 200-char sentence-aware overlap → `all-MiniLM-L6-v2` embeds → batch-upserted to Pinecone with metadata `{document_id: int, chunk_index: int, text: str}`; vector IDs follow the pattern `doc_{document_id}_chunk_{i}`
4. On success/failure the Celery task updates the SQLite `Document.status` to `ready` or `failed`

The Celery worker runs with `--pool=solo` (single-threaded), so only one document is embedded at a time.

### Query Pipeline (voice → audio)
1. Browser records voice via Web Speech API → sends JSON over WebSocket `/ws/talk`: `{query: str, document_id: str}`
   - **Browser compatibility**: Web Speech API requires Chrome or Edge; Firefox is not supported.
2. **Critical**: `document_id` arrives as a string from the browser. It must be cast to `int` before the Pinecone filter — the metadata was stored with an integer key. This is already handled in `api/main.py` with `int(request.get("document_id"))`.
3. `api/retriever.py`: Two-stage retrieval — Pinecone fetches top-15 candidates filtered by `document_id`, then Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) re-ranks to top-3
4. `api/generator.py`: top-3 chunks injected into Groq (`llama-3.3-70b-versatile`, temp=0.3)
5. `api/voice.py`: full answer sent to Sarvam AI TTS (`bulbul:v3`, speaker=`ritu`, `en-IN`) → base64 WAV sent back over WebSocket as `{type: "audio", data: "<base64>"}`

The WebSocket sends two messages per query in sequence: first `{type: "text", data: answer}` so the UI can display the answer, then the `{type: "audio", ...}` message for playback.

There is also a synchronous REST alternative: `POST /ask` with body `{document_id: int, query: str}` runs the same retrieval + generation pipeline and returns `{answer, chunks_used}` without TTS. Useful for debugging the RAG pipeline without voice.

Debug endpoints: `GET /health` returns service status; `GET /db-check` returns total document count from SQLite.

## Key Constraints

- **No document readiness signal**: The frontend has no way to know when Celery has finished embedding. It shows "Upload complete" immediately after the HTTP upload response, but the document won't be queryable for ~10–15 seconds. Uploaded PDFs are saved to `./local_storage/` (bind-mounted, so they persist on the host).
- **SQLite write locks**: `database.py` uses SQLite with `check_same_thread=False`. Fine for development, but concurrent writes from the API and Celery worker can cause locking.
- **Bind mount = live code**: `docker-compose.yml` mounts `.:/app` into both `web` and `worker` containers. Code edits are live, but the server process must be restarted manually (`docker restart rag-fastapi`) since uvicorn runs without `--reload`. The worker container is named `rag-celery` and can be restarted the same way.
- **Image size**: `sentence-transformers` pulls full CUDA PyTorch (~1GB of NVIDIA packages) into the Docker image. The project only uses CPU inference.
- **Celery broker URL**: hardcoded to `redis://redis:6379/0` — uses the Docker Compose service name `redis`, so the worker cannot connect to Redis if run outside Docker.
- **No tests**: There is no test suite or linting configuration in this project.
