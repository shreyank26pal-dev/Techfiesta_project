"""Lightweight document RAG: section-aware chunking, retrieval, and context assembly.

The pipeline is intentionally local and deterministic (TF-IDF + cosine similarity)
so it works without external embedding services or vector databases.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Iterable

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 8
DEFAULT_MAX_CONTEXT_CHARS = 6000
MIN_CHUNK_SCORE = 0.0


@dataclass
class RagChunk:
    """A retrievable slice of a source document."""

    doc_id: str
    source: str
    heading: str
    text: str
    index: int
    score: float = 0.0

    def citation(self) -> str:
        if self.heading:
            return f"[{self.source} · {self.heading}]"
        return f"[{self.source}]"


@dataclass
class RagDocument:
    """Normalized document input for the RAG pipeline."""

    doc_id: str
    source: str
    raw_text: str
    sections: list[dict[str, str]] = field(default_factory=list)


@dataclass
class BuiltContext:
    """Retrieved context ready for prompt injection."""

    text: str
    query: str
    chunks: list[RagChunk] = field(default_factory=list)
    total_chunks: int = 0
    truncated: bool = False

    def to_meta(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "total_chunks": self.total_chunks,
            "chunks_used": len(self.chunks),
            "truncated": self.truncated,
            "sources": [
                {
                    "doc_id": c.doc_id,
                    "source": c.source,
                    "heading": c.heading,
                    "index": c.index,
                    "score": round(c.score, 4),
                }
                for c in self.chunks
            ],
        }


def chunk_text(
    text: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph/sentence boundaries."""
    cleaned = re.sub(r"[ \t]+", " ", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    step_overlap = max(0, min(overlap, chunk_size - 1))

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            window = cleaned[start:end]
            # Prefer the last paragraph break, then sentence break, then word break.
            cut = window.rfind("\n\n")
            if cut < chunk_size // 2:
                cut = window.rfind(". ")
            if cut < chunk_size // 2:
                cut = window.rfind(" ")
            if cut > 0:
                end = start + cut + 1
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(end - step_overlap, start + 1)
    return chunks


def _split_long_section(text: str, chunk_size: int, overlap: int) -> list[str]:
    return chunk_text(text, chunk_size=chunk_size, overlap=overlap)


def chunk_document(
    doc: RagDocument,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[RagChunk]:
    """Chunk a document section-first, falling back to raw text."""
    chunks: list[RagChunk] = []
    sections = [
        (str(s.get("heading", "")).strip(), str(s.get("content", "")).strip())
        for s in (doc.sections or [])
        if str(s.get("content", "")).strip()
    ]
    if not sections and doc.raw_text.strip():
        sections = [("", doc.raw_text)]

    index = 0
    for heading, content in sections:
        body = f"{heading}\n{content}" if heading else content
        for piece in _split_long_section(body, chunk_size, overlap):
            chunks.append(
                RagChunk(
                    doc_id=doc.doc_id,
                    source=doc.source,
                    heading=heading,
                    text=piece,
                    index=index,
                )
            )
            index += 1
    return chunks


def normalize_documents(documents: Iterable[dict[str, Any] | RagDocument]) -> list[RagDocument]:
    """Accept DB document payloads or RagDocument objects and normalize them."""
    normalized: list[RagDocument] = []
    for item in documents:
        if isinstance(item, RagDocument):
            normalized.append(item)
            continue
        payload = item.get("extracted_payload") or {}
        raw_text = str(item.get("raw_text") or payload.get("raw_text") or "")
        sections = item.get("sections") or payload.get("sections") or []
        normalized.append(
            RagDocument(
                doc_id=str(item.get("id") or item.get("doc_id") or ""),
                source=str(item.get("original_filename") or item.get("source") or "document"),
                raw_text=raw_text,
                sections=list(sections) if isinstance(sections, list) else [],
            )
        )
    return normalized


def retrieve_relevant_chunks(
    documents: Iterable[dict[str, Any] | RagDocument],
    query: str,
    *,
    top_k: int = DEFAULT_TOP_K,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
    min_score: float = MIN_CHUNK_SCORE,
) -> tuple[list[RagChunk], int]:
    """Return the top-k document chunks most relevant to the query."""
    docs = normalize_documents(documents)
    all_chunks: list[RagChunk] = []
    for doc in docs:
        all_chunks.extend(chunk_document(doc, chunk_size=chunk_size, overlap=overlap))

    total = len(all_chunks)
    if total == 0:
        return [], 0

    query = (query or "").strip()
    if not query:
        selected = all_chunks[:top_k]
        for chunk in selected:
            chunk.score = 0.0
        return selected, total

    corpus = [f"{c.source} {c.heading} {c.text}" for c in all_chunks]
    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            sublinear_tf=True,
            lowercase=True,
        )
        matrix = vectorizer.fit_transform(corpus)
        query_vec = vectorizer.transform([query])
        scores = cosine_similarity(query_vec, matrix).ravel()
    except ValueError:
        # Empty vocabulary after stop-word removal -> fall back to lexical overlap.
        terms = {t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2}
        scores = [
            sum(1 for t in terms if t in c.text.lower()) / max(1, len(terms))
            for c in all_chunks
        ]

    ranked = sorted(
        zip(all_chunks, scores),
        key=lambda pair: (-float(pair[1]), pair[0].doc_id, pair[0].index),
    )
    selected: list[RagChunk] = []
    for chunk, score in ranked:
        value = float(score)
        if value <= min_score and selected:
            break
        chunk.score = value
        selected.append(chunk)
        if len(selected) >= top_k:
            break
    return selected, total


def build_document_context(
    documents: Iterable[dict[str, Any] | RagDocument],
    query: str = "",
    *,
    top_k: int = DEFAULT_TOP_K,
    max_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> BuiltContext:
    """Retrieve document chunks and assemble a bounded, cited context block."""
    chunks, total = retrieve_relevant_chunks(
        documents,
        query,
        top_k=top_k,
        chunk_size=chunk_size,
        overlap=overlap,
    )
    if not chunks:
        return BuiltContext(text="", query=query, chunks=[], total_chunks=total)

    # Preserve document/section order in the prompt while keeping relevance ranking for cutoff.
    ordered = sorted(chunks, key=lambda c: (c.doc_id, c.index))
    parts: list[str] = []
    used: list[RagChunk] = []
    consumed = 0
    truncated = False

    for chunk in ordered:
        block = f"{chunk.citation()}\n{chunk.text}".strip()
        separator = 2 if parts else 0
        if consumed + separator + len(block) > max_chars:
            remaining = max_chars - consumed - separator
            if remaining > 120:
                parts.append(block[:remaining].rstrip())
                used.append(chunk)
                consumed = max_chars
            truncated = True
            break
        parts.append(block)
        used.append(chunk)
        consumed += separator + len(block)

    text = "\n\n".join(parts).strip()
    return BuiltContext(
        text=text,
        query=query,
        chunks=used,
        total_chunks=total,
        truncated=truncated,
    )
