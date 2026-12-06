import re

from rapidfuzz import fuzz

FUZZY_THRESHOLD = 90
MIN_FUZZY_QUOTE_LENGTH = 20
WHITESPACE = re.compile(r"\s+")


def _normalize_with_positions(text: str) -> tuple[str, list[int]]:
    chars: list[str] = []
    positions: list[int] = []
    for match in re.finditer(r"\S+", text):
        if chars:
            chars.append(" ")
            positions.append(match.start() - 1)
        for offset, char in enumerate(match.group()):
            chars.append(char)
            positions.append(match.start() + offset)
    return "".join(chars), positions


def _expand_to_words(text: str, start: int, end: int) -> tuple[int, int]:
    while start > 0 and not text[start - 1].isspace() and not text[start].isspace():
        start -= 1
    while end < len(text) and not text[end].isspace() and not text[end - 1].isspace():
        end += 1
    return start, end


def find_quote(quote: str, source: str) -> str | None:
    normalized_quote = WHITESPACE.sub(" ", quote).strip()
    if not normalized_quote:
        return None
    normalized_source, positions = _normalize_with_positions(source)
    start = normalized_source.find(normalized_quote)
    if start >= 0:
        end = start + len(normalized_quote)
    else:
        if len(normalized_quote) < MIN_FUZZY_QUOTE_LENGTH or len(normalized_quote) > len(normalized_source):
            return None
        alignment = fuzz.partial_ratio_alignment(
            normalized_quote, normalized_source, score_cutoff=FUZZY_THRESHOLD
        )
        if alignment is None:
            return None
        start, end = _expand_to_words(normalized_source, alignment.dest_start, alignment.dest_end)
        while start < end and normalized_source[start] == " ":
            start += 1
        while end > start and normalized_source[end - 1] == " ":
            end -= 1
        if start == end:
            return None
    return source[positions[start] : positions[end - 1] + 1]


def verify_citations(citations: list[dict], chunks: dict[str, dict]) -> list[dict]:
    verified: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for citation in citations:
        chunk = chunks.get(citation.get("chunk_id", ""))
        if chunk is None:
            continue
        quote = find_quote(citation.get("quote", ""), chunk["text"])
        if quote is None or (chunk["id"], quote) in seen:
            continue
        seen.add((chunk["id"], quote))
        verified.append(
            {
                "chunk_id": chunk["id"],
                "document_id": chunk["document_id"],
                "document_name": chunk["document_name"],
                "page": chunk["page"],
                "quote": quote,
            }
        )
    return verified
