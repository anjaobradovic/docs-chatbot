import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import db
from app.ask import router as ask_router
from app.documents import router as documents_router
from app.openai_client import OpenAIServiceError
from app.search import router as search_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Docs Chatbot", lifespan=lifespan)

app.include_router(documents_router)
app.include_router(search_router)
app.include_router(ask_router)


def _field(loc: tuple) -> str:
    parts = [str(part) for part in loc if part not in ("body", "query", "path")]
    return ".".join(parts) or "request"


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    messages = [f"{_field(error['loc'])}: {error['msg']}" for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Invalid request. " + "; ".join(messages)})


@app.exception_handler(OpenAIServiceError)
async def openai_error(request: Request, exc: OpenAIServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Unexpected server error. Check the backend logs."})


@app.get("/api/health")
def health():
    return {"status": "ok"}
