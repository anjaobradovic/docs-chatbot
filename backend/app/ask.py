from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.openai_client import OpenAIServiceError
from app.qa.answer import answer_question

router = APIRouter(prefix="/api/ask", tags=["ask"])


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    document_ids: list[str] | None = None


class Citation(BaseModel):
    document_id: str
    document_name: str
    page: int
    quote: str


class AskResponse(BaseModel):
    answer: str
    found: bool
    citations: list[Citation]


@router.post("", response_model=AskResponse)
def ask(request: AskRequest) -> dict:
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Question must not be empty.")
    try:
        return answer_question(question, request.document_ids)
    except OpenAIServiceError as exc:
        raise HTTPException(502, str(exc)) from exc
