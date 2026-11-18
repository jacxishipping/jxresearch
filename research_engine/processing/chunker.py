"""Heading-aware document chunker for semantic indexing and retrieval."""

from __future__ import annotations

from dataclasses import dataclass

from research_engine.core.security import compute_sha256


@dataclass
class TextChunk:
    index: int
    text: str
    token_count: int
    content_hash: str
    section_heading: str | None = None


def chunk_markdown(markdown: str, max_words: int = 320, overlap_words: int = 40) -> list[TextChunk]:
    """Split Markdown by headings and sliding word windows while preserving context."""
    sections: list[tuple[str | None, str]] = []
    current_heading: str | None = None
    buffer: list[str] = []

    for line in markdown.splitlines():
        if line.startswith("#"):
            if buffer:
                sections.append((current_heading, "\n".join(buffer).strip()))
                buffer = []
            current_heading = line.lstrip("# ").strip()[:280]
        else:
            buffer.append(line)

    if buffer:
        sections.append((current_heading, "\n".join(buffer).strip()))

    chunks: list[TextChunk] = []
    idx = 0
    for heading, body in sections:
        words = body.split()
        if not words:
            continue
        start = 0
        while start < len(words):
            end = min(len(words), start + max_words)
            slice_text = " ".join(words[start:end]).strip()
            if heading:
                slice_text = f"## {heading}\n{slice_text}"
            chunks.append(
                TextChunk(
                    index=idx,
                    text=slice_text,
                    token_count=max(1, int(len(slice_text.split()) * 1.3)),
                    content_hash=compute_sha256(slice_text),
                    section_heading=heading,
                )
            )
            idx += 1
            if end >= len(words):
                break
            start = max(0, end - overlap_words)

    return chunks
