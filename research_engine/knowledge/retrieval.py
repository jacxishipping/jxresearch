"""Hybrid semantic (pgvector/cosine) + keyword retrieval over stored knowledge chunks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.db.models import Document, DocumentChunk, Embedding
from research_engine.intelligence.router import ModelRouter


@dataclass
class SearchHit:
    chunk_id: str
    document_id: str
    document_title: str
    source_url: str
    domain_code: str | None
    license_category: str
    section_heading: str | None
    excerpt: str
    score: float


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.dot(va, vb) / denom)


async def semantic_search(
    session: AsyncSession,
    query: str,
    *,
    router: ModelRouter | None = None,
    domain_code: str | None = None,
    limit: int = 10,
) -> list[SearchHit]:
    """Perform semantic similarity search when embeddings exist, blended with keyword matching."""
    query_vec: list[float] | None = None
    if router is not None:
        try:
            emb_resp = await router.embed([query])
            if emb_resp.vectors:
                query_vec = emb_resp.vectors[0]
        except Exception:  # noqa: BLE001
            query_vec = None

    stmt = (
        select(DocumentChunk, Document, Embedding)
        .join(Document, DocumentChunk.document_id == Document.id)
        .outerjoin(Embedding, Embedding.chunk_id == DocumentChunk.id)
    )
    if domain_code:
        stmt = stmt.where(Document.domain_code == domain_code)

    rows = (await session.execute(stmt)).all()
    query_terms = [t for t in query.lower().split() if len(t) > 2]

    hits: list[SearchHit] = []
    for chunk, doc, emb in rows:
        text_lower = chunk.content_text.lower()
        kw_hits = sum(1 for term in query_terms if term in text_lower)
        kw_score = (kw_hits / max(1, len(query_terms))) if query_terms else 0.0

        sem_score = 0.0
        if query_vec is not None and emb is not None and emb.vector:
            sem_score = max(0.0, cosine_similarity(query_vec, emb.vector))

        final_score = (0.7 * sem_score + 0.3 * kw_score) if query_vec and emb else kw_score
        if final_score <= 0.0 and query_terms:
            continue

        hits.append(
            SearchHit(
                chunk_id=chunk.id,
                document_id=doc.id,
                document_title=doc.title,
                source_url=doc.canonical_url,
                domain_code=doc.domain_code,
                license_category=doc.license_category,
                section_heading=chunk.section_heading,
                excerpt=chunk.content_text[:450],
                score=round(float(final_score), 4),
            )
        )

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]
