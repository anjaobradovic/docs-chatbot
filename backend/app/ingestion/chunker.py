import re
import uuid
from dataclasses import dataclass
from functools import lru_cache

import tiktoken

from app.ingestion.parser import Page

MAX_TOKENS = 400
OVERLAP_TOKENS = 60
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
TAIL_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n\n")


@dataclass
class Chunk:
    id: str
    document_id: str
    document_name: str
    page: int
    text: str


@dataclass
class _Unit:
    text: str
    starts_paragraph: bool


@lru_cache
def _encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(_encoding().encode(text))


def _split_by_tokens(text: str, size: int) -> list[str]:
    tokens = _encoding().encode(text)
    pieces = (_encoding().decode(tokens[i : i + size]).strip() for i in range(0, len(tokens), size))
    return [piece for piece in pieces if piece]


def _units(text: str, limit: int) -> list[_Unit]:
    units = []
    for paragraph in text.split("\n\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if count_tokens(paragraph) <= limit:
            units.append(_Unit(paragraph, True))
            continue
        pieces = []
        for sentence in SENTENCE_BOUNDARY.split(paragraph):
            if count_tokens(sentence) <= limit:
                pieces.append(sentence)
            else:
                pieces.extend(_split_by_tokens(sentence, limit))
        units.extend(_Unit(piece, index == 0) for index, piece in enumerate(pieces))
    return units


def _tail(text: str, overlap: int) -> str:
    tail = ""
    for start in sorted((m.end() for m in TAIL_BOUNDARY.finditer(text)), reverse=True):
        candidate = text[start:]
        if count_tokens(candidate) > overlap:
            break
        tail = candidate
    if tail:
        return tail
    tokens = _encoding().encode(text)
    if len(tokens) <= overlap:
        return text
    tail = _encoding().decode(tokens[-overlap:])
    space = tail.find(" ")
    return tail[space + 1 :] if 0 <= space < len(tail) - 1 else tail.strip()


def _join(units: list[_Unit]) -> str:
    parts = []
    for index, unit in enumerate(units):
        if index:
            parts.append("\n\n" if unit.starts_paragraph else " ")
        parts.append(unit.text)
    return "".join(parts)


def chunk_text(text: str, max_tokens: int = MAX_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[str]:
    chunks = []
    current: list[_Unit] = []
    size = 0
    for unit in _units(text, max_tokens - overlap):
        tokens = count_tokens(unit.text)
        if current and size + tokens > max_tokens:
            finished = _join(current)
            chunks.append(finished)
            tail = _tail(finished, overlap) if overlap else ""
            current = [_Unit(tail, True)] if tail else []
            size = count_tokens(tail) if tail else 0
        current.append(unit)
        size += tokens
    if current:
        chunks.append(_join(current))
    return chunks


def chunk_pages(
    pages: list[Page],
    document_id: str,
    document_name: str,
    max_tokens: int = MAX_TOKENS,
    overlap: int = OVERLAP_TOKENS,
) -> list[Chunk]:
    return [
        Chunk(
            id=str(uuid.uuid4()),
            document_id=document_id,
            document_name=document_name,
            page=page.number,
            text=text,
        )
        for page in pages
        for text in chunk_text(page.text, max_tokens, overlap)
    ]
