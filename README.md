# docs-chatbot

A web app for asking questions about your own documents. Upload one or more PDF or DOCX files, ask a question, and get an answer with citations: the document, the page and the exact text the answer is based on.

## Requirements

- Python 3.11+
- Node.js 18+
- LibreOffice, used to convert DOCX files to PDF. The `soffice` command must be available in your PATH.
  - macOS: `brew install --cask libreoffice`
  - Ubuntu: `sudo apt install libreoffice`
- An OpenAI API key

## Running locally

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add your OPENAI_API_KEY
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## How it works

1. **Parsing.** PDFs are read page by page with PyMuPDF. DOCX files don't have fixed pages, so they are converted to PDF with LibreOffice first. This way page numbers in citations match what you see when you open the document.
2. **Chunking.** Each page is split into chunks of about 400 tokens with some overlap. A chunk never crosses a page boundary, so every chunk belongs to exactly one page.
3. **Retrieval.** Search is hybrid. Vector search (OpenAI embeddings stored in ChromaDB) finds text with similar meaning, and BM25 (SQLite FTS5) finds exact terms like names, numbers and codes. The two result lists are merged with Reciprocal Rank Fusion.
4. **Answering.** The top chunks are sent to the model, which must answer only from them and return the chunk ID and a verbatim quote for each claim. If the answer is not in the documents, it says so.
5. **Citation check.** Every quote is checked in code against the chunk it claims to come from, first with an exact match and then with a fuzzy match. Quotes that can't be found are dropped. The document name and page always come from stored metadata, not from the model.

