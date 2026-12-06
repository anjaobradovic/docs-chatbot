from functools import lru_cache
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings
from app.ingestion.chunker import Chunk

COLLECTION_NAME = "chunks"


@lru_cache
def _collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(
        path=str(Path(settings.data_dir) / "chroma"),
        settings=ChromaSettings(anonymized_telemetry=False),
    )
    return client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"}, embedding_function=None)


def add_chunks(chunks: list[Chunk], embeddings: list[list[float]]) -> None:
    if not chunks:
        return
    _collection().add(
        ids=[c.id for c in chunks],
        embeddings=embeddings,
        documents=[c.text for c in chunks],
        metadatas=[
            {"chunk_id": c.id, "document_id": c.document_id, "document_name": c.document_name, "page": c.page}
            for c in chunks
        ],
    )


def delete_document(document_id: str) -> None:
    _collection().delete(where={"document_id": document_id})


def search(embedding: list[float], limit: int, document_ids: list[str] | None = None) -> list[str]:
    collection = _collection()
    if collection.count() == 0:
        return []
    result = collection.query(
        query_embeddings=[embedding],
        n_results=limit,
        where={"document_id": {"$in": document_ids}} if document_ids else None,
        include=[],
    )
    return result["ids"][0]
