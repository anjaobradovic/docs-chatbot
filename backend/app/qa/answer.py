from app.qa.generator import generate_answer
from app.qa.verifier import verify_citations
from app.retrieval import hybrid

TOP_K = 8
NOT_FOUND_MESSAGE = "The answer could not be found in the uploaded documents."
NO_VERIFIABLE_SOURCE_MESSAGE = "No verifiable source was found in the documents for this answer."


def _not_found(message: str) -> dict:
    return {"answer": message, "found": False, "citations": []}


def answer_question(question: str, document_ids: list[str] | None = None) -> dict:
    chunks = hybrid.search(question, k=TOP_K, document_ids=document_ids)
    if not chunks:
        return _not_found(NOT_FOUND_MESSAGE)
    result = generate_answer(question, chunks)
    if not result.get("found"):
        return _not_found(result.get("answer") or NOT_FOUND_MESSAGE)
    citations = verify_citations(result.get("citations", []), {chunk["id"]: chunk for chunk in chunks})
    if not citations:
        return _not_found(NO_VERIFIABLE_SOURCE_MESSAGE)
    return {"answer": result["answer"], "found": True, "citations": citations}
