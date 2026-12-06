from app import db
from app.retrieval import lexical, vector_store
from app.retrieval.embeddings import embed_query
from app.retrieval.fusion import reciprocal_rank_fusion

CANDIDATES_PER_SOURCE = 25


def search(query: str, k: int = 8, document_ids: list[str] | None = None) -> list[dict]:
    vector_ids = vector_store.search(embed_query(query), CANDIDATES_PER_SOURCE, document_ids)
    lexical_ids = lexical.search(query, CANDIDATES_PER_SOURCE, document_ids)
    fused = reciprocal_rank_fusion([vector_ids, lexical_ids])[:k]
    chunks = db.get_chunks([chunk_id for chunk_id, _ in fused])
    results = []
    for chunk_id, score in fused:
        chunk = chunks.get(chunk_id)
        if chunk is None:
            continue
        results.append(
            {
                **chunk,
                "score": score,
                "vector_rank": vector_ids.index(chunk_id) + 1 if chunk_id in vector_ids else None,
                "lexical_rank": lexical_ids.index(chunk_id) + 1 if chunk_id in lexical_ids else None,
            }
        )
    return results
