"""Where document chunks and their vectors live.

Qdrant is used when QDRANT_URL is set. Without it the chunks are stored in
Postgres with pgvector, so a small deployment needs only one database.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)
from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionFactory
from app.models import KnowledgeChunk, KnowledgeDoc
from app.services.embeddings import DIMENSIONS


@dataclass(frozen=True)
class Hit:
    doc_id: int
    filename: str
    chunk_idx: int
    text: str
    score: float


class VectorStore(Protocol):
    name: str

    def add(self, doc: KnowledgeDoc, chunks: list[str], vectors: list[list[float]]) -> None: ...

    def copy(self, source: KnowledgeDoc, target: KnowledgeDoc) -> None: ...

    def delete(self, doc: KnowledgeDoc) -> None: ...

    def search(self, workspace_id: int, vector: list[float], limit: int) -> list[Hit]: ...


class PgVectorStore:
    name = "pgvector"

    def add(self, doc: KnowledgeDoc, chunks: list[str], vectors: list[list[float]]) -> None:
        with SessionFactory.begin() as session:
            session.add_all(
                KnowledgeChunk(
                    workspace_id=doc.workspace_id,
                    doc_id=doc.id,
                    chunk_idx=index,
                    text=text,
                    embedding=vector,
                )
                for index, (text, vector) in enumerate(zip(chunks, vectors, strict=True))
            )

    def copy(self, source: KnowledgeDoc, target: KnowledgeDoc) -> None:
        with SessionFactory.begin() as session:
            rows = session.scalars(
                select(KnowledgeChunk).where(KnowledgeChunk.doc_id == source.id)
            ).all()
            session.add_all(
                KnowledgeChunk(
                    workspace_id=target.workspace_id,
                    doc_id=target.id,
                    chunk_idx=row.chunk_idx,
                    text=row.text,
                    embedding=row.embedding,
                )
                for row in rows
            )

    def delete(self, doc: KnowledgeDoc) -> None:
        with SessionFactory.begin() as session:
            session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.doc_id == doc.id))

    def search(self, workspace_id: int, vector: list[float], limit: int) -> list[Hit]:
        distance = KnowledgeChunk.embedding.cosine_distance(vector)
        with SessionFactory() as session:
            rows = session.execute(
                select(KnowledgeChunk, KnowledgeDoc.filename, distance.label("distance"))
                .join(KnowledgeDoc, KnowledgeDoc.id == KnowledgeChunk.doc_id)
                .where(KnowledgeChunk.workspace_id == workspace_id)
                .order_by(distance)
                .limit(limit)
            ).all()
        return [
            Hit(chunk.doc_id, filename, chunk.chunk_idx, chunk.text, 1 - score)
            for chunk, filename, score in rows
        ]


class QdrantStore:
    name = "qdrant"

    def __init__(self, url: str) -> None:
        self._client = QdrantClient(url=url)

    @staticmethod
    def _collection(workspace_id: int) -> str:
        return f"ws_{workspace_id}_kb"

    @staticmethod
    def _only(doc: KnowledgeDoc) -> Filter:
        return Filter(must=[FieldCondition(key="doc_id", match=MatchValue(value=doc.id))])

    def _upsert(self, doc: KnowledgeDoc, items: list[tuple[int, str, list[float]]]) -> None:
        collection = self._collection(doc.workspace_id)
        if not self._client.collection_exists(collection):
            self._client.create_collection(
                collection,
                vectors_config=VectorParams(size=DIMENSIONS, distance=Distance.COSINE),
            )
        self._client.upsert(
            collection,
            points=[
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "doc_id": doc.id,
                        "filename": doc.filename,
                        "chunk_idx": index,
                        "text": text,
                    },
                )
                for index, text, vector in items
            ],
        )

    def add(self, doc: KnowledgeDoc, chunks: list[str], vectors: list[list[float]]) -> None:
        self._upsert(
            doc, [(i, text, vec) for i, (text, vec) in enumerate(zip(chunks, vectors, strict=True))]
        )

    def copy(self, source: KnowledgeDoc, target: KnowledgeDoc) -> None:
        points, _ = self._client.scroll(
            self._collection(source.workspace_id),
            scroll_filter=self._only(source),
            limit=1000,
            with_vectors=True,
        )
        self._upsert(
            target, [(p.payload["chunk_idx"], p.payload["text"], p.vector) for p in points]
        )

    def delete(self, doc: KnowledgeDoc) -> None:
        collection = self._collection(doc.workspace_id)
        if self._client.collection_exists(collection):
            self._client.delete(collection, points_selector=FilterSelector(filter=self._only(doc)))

    def search(self, workspace_id: int, vector: list[float], limit: int) -> list[Hit]:
        collection = self._collection(workspace_id)
        if not self._client.collection_exists(collection):
            return []
        points = self._client.query_points(collection, query=vector, limit=limit).points
        return [Hit(**p.payload, score=p.score) for p in points]


store: VectorStore = QdrantStore(settings.qdrant_url) if settings.qdrant_url else PgVectorStore()
