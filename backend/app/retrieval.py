"""Find the chunks that best answer a question: vector similarity + a small keyword-overlap bonus (hybrid)."""
from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import Chunk, Document
from .embeddings import get_embedder, tokens

KEYWORD_WEIGHT = 0.3


@dataclass
class Hit:
    chunk_id: int
    document_id: int
    filename: str
    page: int
    text: str
    score: float


def keyword_overlap(query: str, text: str) -> float:
    q = set(tokens(query))
    return len(q & set(tokens(text))) / len(q) if q else 0.0


def search(db: Session, query: str, top_k: int = 5, document_ids: list[int] | None = None) -> list[Hit]:
    stmt = select(Chunk, Document.filename, Document.embedder).join(Document)
    if document_ids:
        stmt = stmt.where(Chunk.document_id.in_(document_ids))
    rows = db.execute(stmt).all()
    if not rows:
        return []
    hits: list[Hit] = []
    by_embedder: dict[str, list] = {}
    for chunk, filename, embedder in rows:
        by_embedder.setdefault(embedder, []).append((chunk, filename))
    for embedder_name, items in by_embedder.items():
        q = get_embedder(embedder_name).embed([query])[0]
        m = np.asarray([c.embedding for c, _ in items], dtype=np.float32)
        sims = m @ q
        for (c, fn), sim in zip(items, sims):
            s = float(sim) + KEYWORD_WEIGHT * keyword_overlap(query, c.text)
            hits.append(Hit(c.id, c.document_id, fn, c.page, c.text, round(s, 4)))
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:top_k]
