import openai

from app.config import settings
from app.openai_client import OpenAIServiceError, get_client

BATCH_SIZE = 100


def embed_texts(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        try:
            response = get_client().embeddings.create(model=settings.embedding_model, input=batch)
        except openai.OpenAIError as exc:
            raise OpenAIServiceError(f"Embedding request failed: {exc}") from exc
        vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
    return vectors


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
