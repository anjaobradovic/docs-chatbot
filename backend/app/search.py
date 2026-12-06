from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.openai_client import OpenAIServiceError
from app.retrieval import hybrid

router = APIRouter(prefix="/api/search", tags=["search"])


class SearchResult(BaseModel):
    id: str
    document_id: str
    document_name: str
    page: int
    text: str
    score: float
    vector_rank: int | None
    lexical_rank: int | None


@router.get("", response_model=list[SearchResult])
def search(
    q: str = Query(min_length=1),
    k: int = Query(8, ge=1, le=50),
    document_ids: list[str] | None = Query(None),
) -> list[dict]:
    try:
        return hybrid.search(q, k, document_ids)
    except OpenAIServiceError as exc:
        raise HTTPException(502, str(exc)) from exc
