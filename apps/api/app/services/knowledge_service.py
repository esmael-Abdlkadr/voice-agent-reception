"""Knowledge base ingestion + search: extract, chunk, embed, store, retrieve."""
from __future__ import annotations

import io
import logging
import re

from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.models import KnowledgeDoc
from app.services.embeddings import embed
from app.services.vector_store import Hit, store

log = logging.getLogger(__name__)

MAX_CHUNKS = 200
_SECTION = re.compile(r"^(?=#{1,6} )", re.MULTILINE)


def _extract_text(filename: str, content: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return content.decode("utf-8", errors="replace")


def _chunk_text(text: str) -> list[str]:
    """One chunk per section, so a search for one topic is not hidden behind its neighbours."""
    return [chunk for section in _SECTION.split(text) for chunk in _windows(section)]


def _windows(text: str, chunk_size: int = 450, overlap: int = 80) -> list[str]:
    """Split into overlapping windows that start and end on whole words."""
    text = re.sub(r"\s+", " ", text).strip()
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            end = max(text.rfind(" ", start + chunk_size // 2, end), start + chunk_size // 2)
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        next_word = text.find(" ", end - overlap, end)
        start = end if next_word == -1 else next_word + 1
    return [chunk for chunk in chunks if chunk]


def ingest(session: Session, doc: KnowledgeDoc, content: bytes) -> None:
    """Index the document and set its final status. Failures are kept on the row."""
    try:
        chunks = _chunk_text(_extract_text(doc.filename, content))[:MAX_CHUNKS]
        if not chunks:
            doc.status = "failed"
        else:
            store.add(doc, chunks, embed(chunks, "RETRIEVAL_DOCUMENT"))
            doc.status = "ready"
            doc.chunk_count = len(chunks)
    except Exception:
        log.exception("Knowledge ingest failed for doc id=%s", doc.id)
        doc.status = "failed"
    session.commit()


def search(workspace_id: int, query: str, limit: int = 5) -> list[Hit]:
    [vector] = embed([query], "RETRIEVAL_QUERY")
    return store.search(workspace_id, vector, limit)
