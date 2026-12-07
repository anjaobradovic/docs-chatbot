import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

import openai

from app.config import settings

logger = logging.getLogger(__name__)


class OpenAIServiceError(Exception):
    status_code = 502


class OpenAIKeyMissingError(OpenAIServiceError):
    status_code = 503


@lru_cache
def get_client() -> openai.OpenAI:
    if not settings.openai_api_key:
        raise OpenAIKeyMissingError("The OpenAI API key is not configured. Set OPENAI_API_KEY in backend/.env and restart the server.")
    return openai.OpenAI(api_key=settings.openai_api_key)


def _describe(exc: openai.OpenAIError) -> str:
    if isinstance(exc, openai.AuthenticationError):
        return "the OpenAI API key was rejected. Check OPENAI_API_KEY in backend/.env."
    if isinstance(exc, openai.RateLimitError):
        return "the OpenAI rate limit or quota was exceeded. Try again later or check your OpenAI billing."
    if isinstance(exc, openai.APITimeoutError):
        return "the OpenAI API timed out. Try again."
    if isinstance(exc, openai.APIConnectionError):
        return "the OpenAI API could not be reached. Check your network connection."
    if isinstance(exc, openai.NotFoundError):
        return "the configured OpenAI model was not found. Check EMBEDDING_MODEL and CHAT_MODEL in backend/.env."
    if isinstance(exc, openai.APIStatusError):
        return f"the OpenAI API returned an error (status {exc.status_code}). Try again later."
    return "an unexpected OpenAI error occurred."


@contextmanager
def openai_errors(action: str) -> Iterator[None]:
    try:
        yield
    except openai.OpenAIError as exc:
        logger.warning("%s failed: %s", action, exc)
        raise OpenAIServiceError(f"{action} failed: {_describe(exc)}") from exc
