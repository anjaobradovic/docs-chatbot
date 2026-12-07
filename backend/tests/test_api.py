from pathlib import Path

from fastapi.testclient import TestClient

from app.qa.answer import NO_VERIFIABLE_SOURCE_MESSAGE
from app.retrieval import vector_store
from tests.conftest import SAMPLE_PAGES, FakeChat, fake_embedding, requires_soffice

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}
WARRANTY_QUESTION = "What is the warranty period?"


def upload(client: TestClient, *paths: Path):
    files = [("files", (path.name, path.read_bytes(), MEDIA_TYPES[path.suffix])) for path in paths]
    return client.post("/api/documents", files=files)


def upload_ok(client: TestClient, *paths: Path) -> dict[str, dict]:
    response = upload(client, *paths)
    assert response.status_code == 201, response.text
    return {document["name"]: document for document in response.json()}


def ask(client: TestClient, question: str, document_ids: list[str] | None = None) -> dict:
    response = client.post("/api/ask", json={"question": question, "document_ids": document_ids})
    assert response.status_code == 200, response.text
    return response.json()


@requires_soffice
def test_upload_pdf_and_docx_together(client: TestClient, sample_pdf: Path, sample_docx: Path):
    documents = upload_ok(client, sample_pdf, sample_docx)
    assert set(documents) == {"sample.pdf", "policy.docx"}
    assert documents["sample.pdf"]["page_count"] == 3
    assert documents["policy.docx"]["page_count"] == 2
    for document in documents.values():
        assert document["chunk_count"] >= document["page_count"]
        assert document["pages_without_text"] == 0
    results = client.get("/api/search", params={"q": "returns accepted delivery"}).json()
    assert results[0]["document_name"] == "policy.docx"
    assert results[0]["page"] == 2


def test_upload_unsupported_file_is_rejected(client: TestClient, tmp_path: Path):
    path = tmp_path / "notes.txt"
    path.write_text("The warranty period is 24 months.")
    response = upload(client, path)
    assert response.status_code == 400
    assert "notes.txt" in response.json()["detail"]
    assert client.get("/api/documents").json() == []


def test_list_and_delete_documents(client: TestClient, sample_pdf: Path, manual_pdf: Path):
    documents = upload_ok(client, sample_pdf, manual_pdf)
    sample_id = documents["sample.pdf"]["id"]
    manual_id = documents["manual.pdf"]["id"]
    assert documents["sample.pdf"]["page_count"] == 3
    assert documents["sample.pdf"]["chunk_count"] == 3
    assert documents["manual.pdf"]["chunk_count"] == 1

    listed = client.get("/api/documents").json()
    assert {document["id"] for document in listed} == {sample_id, manual_id}

    before = client.get("/api/search", params={"q": "warranty period accessories"}).json()
    assert manual_id in {result["document_id"] for result in before}

    assert client.delete(f"/api/documents/{manual_id}").status_code == 204
    assert [document["id"] for document in client.get("/api/documents").json()] == [sample_id]
    after = client.get("/api/search", params={"q": "warranty period accessories"}).json()
    assert after
    assert {result["document_id"] for result in after} == {sample_id}
    remaining_vectors = vector_store.search(fake_embedding("warranty period accessories"), 50)
    assert set(remaining_vectors) == {result["id"] for result in after}
    assert client.get(f"/api/documents/{manual_id}/file").status_code == 404
    assert client.delete(f"/api/documents/{manual_id}").status_code == 404


def test_search_ranks_matching_page_first(client: TestClient, sample_pdf: Path):
    upload_ok(client, sample_pdf)
    results = client.get("/api/search", params={"q": "warranty period"}).json()
    assert results[0]["document_name"] == "sample.pdf"
    assert results[0]["page"] == 2
    assert results[0]["text"] == SAMPLE_PAGES[1]


def test_ask_honest_answer_is_cited(client: TestClient, sample_pdf: Path):
    upload_ok(client, sample_pdf)
    result = ask(client, WARRANTY_QUESTION)
    assert result["found"] is True
    [citation] = result["citations"]
    assert citation["document_name"] == "sample.pdf"
    assert citation["page"] == 2
    assert citation["quote"] in SAMPLE_PAGES[1]


def test_ask_drops_hallucinated_citation(client: TestClient, fake_chat: FakeChat, sample_pdf: Path):
    upload_ok(client, sample_pdf)
    fake_chat.mode = "hallucinating"
    result = ask(client, WARRANTY_QUESTION)
    assert result == {"answer": NO_VERIFIABLE_SOURCE_MESSAGE, "found": False, "citations": []}


def test_ask_not_found(client: TestClient, fake_chat: FakeChat, sample_pdf: Path):
    upload_ok(client, sample_pdf)
    fake_chat.mode = "not_found"
    result = ask(client, "Who is the CEO?")
    assert result["found"] is False
    assert result["citations"] == []


def test_ask_limited_to_selected_document(
    client: TestClient, fake_chat: FakeChat, sample_pdf: Path, manual_pdf: Path
):
    documents = upload_ok(client, sample_pdf, manual_pdf)
    manual_id = documents["manual.pdf"]["id"]
    result = ask(client, WARRANTY_QUESTION, document_ids=[manual_id])
    assert result["found"] is True
    assert result["citations"]
    assert {citation["document_id"] for citation in result["citations"]} == {manual_id}
    manual_chunks = client.get("/api/search", params={"q": WARRANTY_QUESTION, "document_ids": [manual_id]}).json()
    assert {chunk_id for chunk_id, _ in fake_chat.excerpts} == {chunk["id"] for chunk in manual_chunks}
