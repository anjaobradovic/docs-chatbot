import re
from pathlib import Path

import pymupdf
import pytest

from app.ingestion.chunker import chunk_pages, chunk_text, count_tokens
from app.ingestion.parser import parse_pdf

PAGE_COUNT = 3
SENTENCES_PER_PARAGRAPH = 8
PARAGRAPHS_PER_PAGE = 6
MAX_TOKENS = 120
OVERLAP = 30
MARKER = re.compile(r"\bP(\d+)S\d+\b")


def _sentence(page: int, index: int) -> str:
    return f"P{page}S{index} the quick brown fox jumps over the lazy dog near the river bank."


def _page_text(page: int) -> str:
    paragraphs = []
    for p in range(PARAGRAPHS_PER_PAGE):
        start = p * SENTENCES_PER_PARAGRAPH
        paragraphs.append(" ".join(_sentence(page, start + i) for i in range(SENTENCES_PER_PARAGRAPH)))
    return "\n\n".join(paragraphs)


@pytest.fixture
def pdf_path(tmp_path: Path) -> Path:
    path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    for number in range(1, PAGE_COUNT + 1):
        page = doc.new_page()
        overflow = page.insert_textbox(page.rect + (40, 40, -40, -40), _page_text(number), fontsize=8)
        assert overflow >= 0
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def chunks(pdf_path: Path):
    pages = parse_pdf(pdf_path)
    return chunk_pages(pages, "doc-1", "sample.pdf", max_tokens=MAX_TOKENS, overlap=OVERLAP)


def test_parser_keeps_page_numbers(pdf_path: Path):
    pages = parse_pdf(pdf_path)
    assert [p.number for p in pages] == list(range(1, PAGE_COUNT + 1))
    for page in pages:
        assert {int(n) for n in MARKER.findall(page.text)} == {page.number}


def test_page_numbers_are_correct(chunks):
    assert {c.page for c in chunks} == set(range(1, PAGE_COUNT + 1))
    for chunk in chunks:
        assert {int(n) for n in MARKER.findall(chunk.text)} == {chunk.page}
        assert chunk.document_id == "doc-1"
        assert chunk.document_name == "sample.pdf"


def test_no_chunk_crosses_a_page(chunks):
    for chunk in chunks:
        assert len({n for n in MARKER.findall(chunk.text)}) == 1


def test_every_page_is_split_into_multiple_chunks(chunks):
    for number in range(1, PAGE_COUNT + 1):
        assert sum(1 for c in chunks if c.page == number) > 1


def test_chunks_respect_token_limit(chunks):
    for chunk in chunks:
        assert count_tokens(chunk.text) <= MAX_TOKENS + 5


def test_chunks_cover_all_sentences(chunks):
    for number in range(1, PAGE_COUNT + 1):
        found = {m.group(0) for c in chunks if c.page == number for m in MARKER.finditer(c.text)}
        expected = {f"P{number}S{i}" for i in range(SENTENCES_PER_PARAGRAPH * PARAGRAPHS_PER_PAGE)}
        assert found == expected


def test_consecutive_chunks_on_a_page_overlap(chunks):
    for previous, current in zip(chunks, chunks[1:]):
        if previous.page != current.page:
            continue
        overlap = next(
            (current.text[:k] for k in range(len(current.text), 0, -1) if previous.text.endswith(current.text[:k])),
            "",
        )
        assert overlap, "expected the next chunk to start with the end of the previous chunk"
        assert 0 < count_tokens(overlap) <= OVERLAP


def test_chunks_prefer_sentence_boundaries(chunks):
    for chunk in chunks:
        assert chunk.text.startswith("P")
        assert chunk.text.endswith(".")


def test_overlap_can_be_disabled():
    text = _page_text(1)
    pieces = chunk_text(text, max_tokens=MAX_TOKENS, overlap=0)
    markers = [m.group(0) for piece in pieces for m in MARKER.finditer(piece)]
    assert len(pieces) > 1
    assert markers == [f"P1S{i}" for i in range(SENTENCES_PER_PARAGRAPH * PARAGRAPHS_PER_PAGE)]


def test_pages_without_text_are_kept_empty_and_produce_no_chunks(tmp_path: Path):
    path = tmp_path / "scanned.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Only this page has text.")
    doc.new_page()
    doc.save(path)
    doc.close()
    pages = parse_pdf(path)
    assert [bool(p.text) for p in pages] == [True, False]
    assert {c.page for c in chunk_pages(pages, "doc-1", "scanned.pdf")} == {1}
