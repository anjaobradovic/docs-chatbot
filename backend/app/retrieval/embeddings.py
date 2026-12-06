from functools import lru_cache

import openai

from app.config import settings

BATCH_SIZE = 100


class EmbeddingError(Exception):
    pass


@lru_cache
def _client() -> openai.OpenAI:
    if not settings.openai_api_key:
        raise EmbeddingError("OPENAI_API_KEY is not set. Add it to backend/.env.")
    return openai.OpenAI(api_key=settings.openai_api_key)


def embed_texts(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        try:
            response = _client().embeddings.create(model=settings.embedding_model, input=batch)
        except openai.OpenAIError as exc:
            raise EmbeddingError(f"Embedding request failed: {exc}") from exc
        vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
    return vectors


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
