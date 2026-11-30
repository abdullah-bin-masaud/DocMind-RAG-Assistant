# DocMind: ask your documents, get answers with page citations

[![ci](https://github.com/abdullah-bin-masaud/DocMind-RAG-Assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/abdullah-bin-masaud/DocMind-RAG-Assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue) ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688)
![React](https://img.shields.io/badge/React-TypeScript-61dafb) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-SQLAlchemy-336791)
![License](https://img.shields.io/badge/license-MIT-green)

Long PDFs (handbooks, policies, manuals, research papers) are slow to search and easy to misread. DocMind is a
**Retrieval-Augmented Generation (RAG)** app: upload documents, ask questions in plain English, and get a short
answer where **every fact links to the exact page it came from**. If the answer is not in the documents, it says so
instead of guessing.

![DocMind answering questions about a sample student handbook](docs/screenshot.png)
*Live run with a free LLM (Groq, `openai/gpt-oss-120b`) on the fictional sample handbook in `sample_docs/`.
The third question has no answer in the document, so DocMind refuses rather than inventing one.*

## Features
- **Upload PDF, TXT or Markdown**: text is extracted, cleaned (PDF line-wraps and hyphenation fixed) and split
  into overlapping chunks that remember their page number.
- **Hybrid retrieval**: vector similarity plus a keyword-overlap bonus, so both meaning and exact terms
  (numbers, names, course codes) are found.
- **Grounded answers with citations**: the LLM only sees the retrieved passages and must cite them as `[1]`;
  citations are clickable in the UI and open the source passage.
- **Works offline**: with no API key it returns the best-matching sentences with citations (extractive mode).
- **Any OpenAI-compatible LLM**: Groq, Gemini, OpenRouter or a local Ollama. The model is chosen automatically
  from the provider's model list, and if a model is retired it switches to another instead of failing.
- **Two embedders**: an offline feature-hashing embedder (no download, deterministic) or Gemini embeddings
  (semantic). Each document remembers which one indexed it.
- **SQLite or PostgreSQL** with the same code (SQLAlchemy 2); Docker Compose runs it with PostgreSQL.
- **Tested**: 19 unit/API tests; CI also runs an end-to-end check against a real PostgreSQL service and builds
  the frontend and the Docker image.

## How it works
```mermaid
flowchart LR
    U[Upload PDF/TXT/MD] --> X[Extract + clean text per page]
    X --> C[Chunk ~900 chars, 150 overlap, keep page no.]
    C --> E[Embed chunks]
    E --> DB[(SQLite / PostgreSQL)]
    Q[Question] --> QE[Embed question]
    QE --> R[Hybrid search: cosine + keyword bonus]
    DB --> R
    R --> P[Prompt with numbered sources]
    P --> L{LLM key set?}
    L -- yes --> G[LLM answer citing 1, 2...]
    L -- no / API down --> S[Extractive answer: best sentences]
    G --> A[Answer + cited sources]
    S --> A
```

| Step | File | Notes |
|---|---|---|
| Ingestion | `backend/app/ingest.py` | pypdf extraction, cleaning, sentence-aware chunking with overlap |
| Embeddings | `backend/app/embeddings.py` | hashing vectoriser (words + bigrams, sublinear TF, L2) or Gemini API |
| Retrieval | `backend/app/retrieval.py` | cosine similarity + 0.3 x keyword overlap, top-k |
| Generation | `backend/app/llm.py` | grounded prompt, auto model selection, citation normalisation, offline fallback |
| API | `backend/app/main.py` | FastAPI: `/api/documents` (upload/list/delete), `/api/ask`, `/api/health` |
| UI | `frontend/src/` | React + TypeScript (Vite): drag-and-drop library, chat, clickable citations |

## Run it

**Locally (Python 3.11+ and Node 18+)**
```bash
cp .env.example .env            # optional: add LLM_API_KEY (free key from console.groq.com)
cd frontend && npm install && npm run build && cd ..
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload   # open http://localhost:8000
```
For frontend development run `npm run dev` in `frontend/` (port 5173, proxies `/api` to the backend).

**With Docker (PostgreSQL included)**
```bash
cp .env.example .env
docker compose up --build       # http://localhost:8000
```

**Deploy free on Render**: New + > Blueprint > pick this repo (`render.yaml`), then set `LLM_API_KEY`.

**Tests**
```bash
cd backend && pytest -q
```

## API
```bash
curl -F "file=@sample_docs/student_handbook_sample.pdf" localhost:8000/api/documents
curl -H "Content-Type: application/json" -d '{"question":"How is the FYP evaluated?"}' localhost:8000/api/ask
```
Interactive docs: `http://localhost:8000/docs`.

## Design decisions
- **Citations are enforced, not hoped for**: the API returns only the sources the answer actually cites, so a
  "not found" answer shows no misleading sources.
- **Failure never breaks the app**: API errors, timeouts or a retired model fall back to extractive answers.
- **Chunk overlap**: answers that cross a chunk boundary are still retrieved.
- **Offline-first embedder**: tests and CI need no network or keys; switch to semantic embeddings with one
  environment variable.

## Limitations and next steps
- Scanned PDFs need OCR first (planned: Tesseract step for image-only pages).
- For very large collections, move vectors to `pgvector` with an index instead of in-memory scoring.
- Add answer-quality evaluation (a small question set with expected answers) to compare embedders and chunk sizes.

## License
MIT. The sample handbook in `sample_docs/` is fictional and written for this demo.
