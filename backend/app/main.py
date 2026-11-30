"""DocMind API: upload documents, ask questions, get answers with page citations."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import llm
from .config import settings
from .db import Chunk, Document, get_session, init_db
from .embeddings import get_embedder
from .ingest import IngestError, chunk, extract_pages
from .retrieval import search

STATIC = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="DocMind", version="1.0.0", lifespan=lifespan,
              description="Ask questions about your documents and get answers with page citations.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    document_ids: list[int] | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class SourceOut(BaseModel):
    n: int
    document_id: int
    filename: str
    page: int
    text: str
    score: float


class AskOut(BaseModel):
    answer: str
    mode: str
    sources: list[SourceOut]


@app.get("/api/health")
def health():
    return {"status": "ok", "llm": bool(settings.llm_api_key), "embedder": get_embedder().name}


@app.get("/api/documents")
def list_documents(db: Session = Depends(get_session)):
    counts = dict(db.execute(select(Chunk.document_id, func.count()).group_by(Chunk.document_id)).all())
    docs = db.scalars(select(Document).order_by(Document.created_at.desc())).all()
    return [{"id": d.id, "filename": d.filename, "pages": d.pages, "characters": d.characters,
             "chunks": counts.get(d.id, 0), "embedder": d.embedder, "created_at": d.created_at.isoformat()}
            for d in docs]


@app.post("/api/documents", status_code=201)
async def upload(file: UploadFile = File(...), db: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
    try:
        pages = extract_pages(file.filename or "upload.txt", data)
    except IngestError as e:
        raise HTTPException(422, str(e)) from e
    pieces = chunk(pages, settings.chunk_size, settings.chunk_overlap)
    embedder = get_embedder()
    vectors = embedder.embed([p.text for p in pieces])
    doc = Document(filename=file.filename or "upload", pages=len(pages), characters=sum(map(len, pages)),
                   embedder=embedder.name)
    doc.chunks = [Chunk(position=i, page=p.page, text=p.text, embedding=v.tolist())
                  for i, (p, v) in enumerate(zip(pieces, vectors))]
    db.add(doc)
    db.commit()
    return {"id": doc.id, "filename": doc.filename, "pages": doc.pages, "chunks": len(pieces)}


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_session)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    db.delete(doc)
    db.commit()


@app.post("/api/ask", response_model=AskOut)
def ask(body: AskIn, db: Session = Depends(get_session)):
    hits = search(db, body.question, body.top_k or settings.top_k, body.document_ids)
    text, mode = llm.answer(body.question, hits)
    used = llm.cited(text)  # show only the sources the answer actually cites (none for "not found")
    return AskOut(answer=text, mode=mode, sources=[
        SourceOut(n=i, document_id=h.document_id, filename=h.filename, page=h.page, text=h.text, score=h.score)
        for i, h in enumerate(hits, 1) if i in used])


# Serve the built React app (frontend/dist) from the same server in production.
if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = STATIC / path
        return FileResponse(f if path and f.is_file() else STATIC / "index.html")
