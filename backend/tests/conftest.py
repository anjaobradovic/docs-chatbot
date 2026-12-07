import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.ingestion.parser import SOFFICE_CANDIDATES
from app.main import app
from app.qa import generator
from app.retrieval import embeddings, vector_store

DIMENSIONS = 256
WORD = re.compile(r"\w+")
EXCERPT = re.compile(r'<excerpt id="([^"]+)" document="[^"]*" page="\d+">\n(.*?)\n</excerpt>', re.DOTALL)
SENTENCE = re.compile(r"(?<=[.!?])\s+")
HALLUCINATED_QUOTE = "The warranty can be transferred to a new owner free of charge at any time."

SAMPLE_PAGES = [
    "The company was founded in Berlin in 1998.",
    "The warranty period is 24 months.",
    "Customer support is available on weekdays.",
]
MANUAL_PAGES = ["The warranty period for accessories is 6 months."]
DOCX_PAGES = [
    "Shipping is free for orders above fifty euros.",
    "Returns are accepted within thirty days of delivery.",
]

soffice_installed = any(shutil.which(candidate) for candidate in SOFFICE_CANDIDATES)
requires_soffice = pytest.mark.skipif(
    not soffice_installed,
    reason="LibreOffice ('soffice') is not installed, so DOCX files cannot be converted to PDF.",
)


def fake_embedding(text: str) -> list[float]:
    vector = [0.0] * DIMENSIONS
    for word in WORD.findall(text.lower()):
        bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMENSIONS
        vector[bucket] += 1.0
    norm = math.sqrt(sum(value * value for value in vector))
    if not norm:
        vector[0] = 1.0
        return vector
    return [value / norm for value in vector]


class FakeEmbeddings:
    def create(self, model: str, input: list[str]) -> SimpleNamespace:
        return SimpleNamespace(
            data=[SimpleNamespace(index=index, embedding=fake_embedding(text)) for index, text in enumerate(input)]
        )


class FakeChat:
    def __init__(self) -> None:
        self.mode = "honest"
        self.excerpts: list[tuple[str, str]] = []
        self.completions = SimpleNamespace(create=self.create)

    def create(self, model: str, messages: list[dict], **kwargs) -> SimpleNamespace:
        self.excerpts = EXCERPT.findall(messages[-1]["content"])
        chunk_id, text = self.excerpts[0]
        if self.mode == "honest":
            quote = SENTENCE.split(text.strip())[0]
            result = {"answer": quote, "found": True, "citations": [{"chunk_id": chunk_id, "quote": quote}]}
        elif self.mode == "hallucinating":
            result = {
                "answer": HALLUCINATED_QUOTE,
                "found": True,
                "citations": [{"chunk_id": chunk_id, "quote": HALLUCINATED_QUOTE}],
            }
        elif self.mode == "not_found":
            result = {"answer": "The documents do not mention this.", "found": False, "citations": []}
        else:
            raise ValueError(f"Unknown fake chat mode: {self.mode}")
        message = SimpleNamespace(content=json.dumps(result), refusal=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def fake_chat() -> FakeChat:
    return FakeChat()


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_chat: FakeChat):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path / "data"))
    fake_client = SimpleNamespace(embeddings=FakeEmbeddings(), chat=fake_chat)
    monkeypatch.setattr(embeddings, "get_client", lambda: fake_client)
    monkeypatch.setattr(generator, "get_client", lambda: fake_client)
    vector_store._collection.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    vector_store._collection.cache_clear()


def _build_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text, fontsize=12)
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    return _build_pdf(tmp_path / "sample.pdf", SAMPLE_PAGES)


@pytest.fixture
def manual_pdf(tmp_path: Path) -> Path:
    return _build_pdf(tmp_path / "manual.pdf", MANUAL_PAGES)


@pytest.fixture
def sample_docx(tmp_path: Path) -> Path:
    path = tmp_path / "policy.docx"
    document = docx.Document()
    document.add_paragraph(DOCX_PAGES[0])
    document.add_page_break()
    document.add_paragraph(DOCX_PAGES[1])
    document.save(path)
    return path
