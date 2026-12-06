from app.qa.verifier import find_quote, verify_citations

SOURCE = (
    "The warranty covers manufacturing defects for a period of 24 months\n"
    "from the date of purchase.  Damage caused by misuse, accidents or\n"
    "unauthorized repairs is not covered. Claims must be submitted online."
)

CHUNKS = {
    "chunk-1": {
        "id": "chunk-1",
        "document_id": "doc-1",
        "document_name": "warranty.pdf",
        "page": 3,
        "text": SOURCE,
    },
    "chunk-2": {
        "id": "chunk-2",
        "document_id": "doc-2",
        "document_name": "manual.pdf",
        "page": 7,
        "text": "Press and hold the power button for ten seconds to reset the device.",
    },
}


def _verify(chunk_id: str, quote: str) -> list[dict]:
    return verify_citations([{"chunk_id": chunk_id, "quote": quote}], CHUNKS)


def test_exact_match():
    quote = "Claims must be submitted online."
    [citation] = _verify("chunk-1", quote)
    assert citation["quote"] == quote


def test_whitespace_differences_return_source_span():
    quote = "for a period of 24 months from the date of purchase."
    [citation] = _verify("chunk-1", quote)
    assert citation["quote"] == "for a period of 24 months\nfrom the date of purchase."
    assert citation["quote"] in SOURCE


def test_whitespace_differences_in_quote():
    [citation] = _verify("chunk-1", "  Damage caused by   misuse,\taccidents or unauthorized repairs is not covered.")
    assert citation["quote"] == "Damage caused by misuse, accidents or\nunauthorized repairs is not covered."


def test_near_match_is_replaced_with_exact_source_span():
    quote = "Damage caused by misuse, accident or unauthorised repairs is not covered."
    [citation] = _verify("chunk-1", quote)
    assert citation["quote"] != quote
    assert citation["quote"] in SOURCE
    assert citation["quote"].startswith("Damage caused by misuse")
    assert citation["quote"].endswith("is not covered.")


def test_hallucinated_quote_is_dropped():
    assert _verify("chunk-1", "The warranty can be extended to five years for a small fee.") == []


def test_quote_from_another_chunk_is_dropped():
    assert _verify("chunk-1", "Press and hold the power button for ten seconds to reset the device.") == []


def test_unknown_chunk_id_is_dropped():
    assert _verify("chunk-999", "Claims must be submitted online.") == []


def test_metadata_comes_from_chunk():
    citations = verify_citations(
        [{"chunk_id": "chunk-2", "quote": "Press and hold the power button", "page": 99, "document_name": "fake.pdf"}],
        CHUNKS,
    )
    assert citations == [
        {
            "chunk_id": "chunk-2",
            "document_id": "doc-2",
            "document_name": "manual.pdf",
            "page": 7,
            "quote": "Press and hold the power button",
        }
    ]


def test_only_failing_citations_are_dropped_and_duplicates_removed():
    citations = verify_citations(
        [
            {"chunk_id": "chunk-1", "quote": "Claims must be submitted online."},
            {"chunk_id": "chunk-1", "quote": "Claims must be submitted online."},
            {"chunk_id": "unknown", "quote": "Claims must be submitted online."},
            {"chunk_id": "chunk-2", "quote": "Hold the reset button while plugging in the cable."},
            {"chunk_id": "chunk-2", "quote": "to reset the device."},
        ],
        CHUNKS,
    )
    assert [(c["chunk_id"], c["quote"]) for c in citations] == [
        ("chunk-1", "Claims must be submitted online."),
        ("chunk-2", "to reset the device."),
    ]


def test_short_or_empty_quotes_are_not_fuzzy_matched():
    assert find_quote("", SOURCE) is None
    assert find_quote("   ", SOURCE) is None
    assert find_quote("warranty coverz", SOURCE) is None


def test_quote_longer_than_source_is_dropped():
    assert find_quote(CHUNKS["chunk-2"]["text"] + " Then wait for the light to turn green.", CHUNKS["chunk-2"]["text"]) is None
