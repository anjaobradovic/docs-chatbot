import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app import db
from app.config import settings
from app.ingestion.chunker import chunk_pages
from app.ingestion.parser import DocumentParseError, LibreOfficeNotFoundError, ensure_pdf, parse_pdf
from app.retrieval import vector_store
from app.retrieval.embeddings import embed_texts

ALLOWED_SUFFIXES = {".pdf", ".docx"}

router = APIRouter(prefix="/api/documents", tags=["documents"])


class DocumentOut(BaseModel):
    id: str
    name: str
    page_count: int
    chunk_count: int
    created_at: str


class UploadedDocumentOut(DocumentOut):
    pages_without_text: int


def files_dir() -> Path:
    path = Path(settings.data_dir) / "files"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _pdf_path(document_id: str) -> Path:
    return files_dir() / f"{document_id}.pdf"


def _delete_files(original: Path, document_id: str) -> None:
    original.unlink(missing_ok=True)
    _pdf_path(document_id).unlink(missing_ok=True)


def _remove(document: dict) -> None:
    vector_store.delete_document(document["id"])
    db.delete_document(document["id"])
    _delete_files(files_dir() / document["stored_name"], document["id"])


def _ingest(upload: UploadFile) -> dict:
    name = Path(upload.filename).name
    document_id = str(uuid.uuid4())
    stored_name = f"{document_id}{Path(name).suffix.lower()}"
    path = files_dir() / stored_name
    with path.open("wb") as out:
        shutil.copyfileobj(upload.file, out)
    try:
        pages = parse_pdf(ensure_pdf(path))
        chunks = chunk_pages(pages, document_id, name)
        if not chunks:
            raise DocumentParseError("No extractable text was found. Scanned documents are not supported.")
        embeddings = embed_texts([chunk.text for chunk in chunks])
        document = {
            "id": document_id,
            "name": name,
            "stored_name": stored_name,
            "page_count": len(pages),
            "chunk_count": len(chunks),
            "created_at": datetime.now(UTC).isoformat(),
        }
        db.insert_document(document, chunks)
    except Exception:
        _delete_files(path, document_id)
        raise
    try:
        vector_store.add_chunks(chunks, embeddings)
    except Exception:
        _remove(document)
        raise
    return {**document, "pages_without_text": sum(1 for page in pages if not page.text)}


@router.post("", response_model=list[UploadedDocumentOut], status_code=201)
def upload_documents(files: list[UploadFile] = File(...)) -> list[dict]:
    for upload in files:
        if Path(upload.filename or "").suffix.lower() not in ALLOWED_SUFFIXES:
            raise HTTPException(400, f"{upload.filename or 'File'}: unsupported file type. Only PDF and DOCX files are allowed.")
    created: list[dict] = []
    try:
        for upload in files:
            created.append(_ingest(upload))
    except Exception as exc:
        for document in created:
            _remove(document)
        if isinstance(exc, LibreOfficeNotFoundError):
            raise HTTPException(500, str(exc)) from exc
        if isinstance(exc, DocumentParseError):
            raise HTTPException(422, f"{upload.filename}: {exc}") from exc
        raise
    return created


@router.get("", response_model=list[DocumentOut])
def list_documents() -> list[dict]:
    return db.list_documents()


@router.get("/{document_id}/file")
def get_document_file(document_id: str) -> FileResponse:
    document = db.get_document(document_id)
    path = _pdf_path(document_id)
    if document is None or not path.exists():
        raise HTTPException(404, "Document not found.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"{Path(document['name']).stem}.pdf",
        content_disposition_type="inline",
    )


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str) -> Response:
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(404, "Document not found.")
    _remove(document)
    return Response(status_code=204)
