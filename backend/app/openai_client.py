from functools import lru_cache

import openai

from app.config import settings


class OpenAIServiceError(Exception):
    pass


@lru_cache
def get_client() -> openai.OpenAI:
    if not settings.openai_api_key:
        raise OpenAIServiceError("OPENAI_API_KEY is not set. Add it to backend/.env.")
    return openai.OpenAI(api_key=settings.openai_api_key)
