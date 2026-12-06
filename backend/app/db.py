import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import settings
from app.ingestion.chunker import Chunk
from app.ingestion.parser import Page

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pages (
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    raw_text TEXT NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (document_id, page)
);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    document_name TEXT NOT NULL,
    page INTEGER NOT NULL,
    position INTEGER NOT NULL,
    text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunks_document_id ON chunks(document_id);
CREATE TRIGGER IF NOT EXISTS chunks_fts_insert AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text) VALUES (new.rowid, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_fts_delete AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.rowid, old.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_fts_update AFTER UPDATE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.rowid, old.text);
    INSERT INTO chunks_fts(rowid, text) VALUES (new.rowid, new.text);
END;
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE chunks_fts USING fts5(
    text,
    content='chunks',
    content_rowid='rowid',
    tokenize='porter unicode61'
);
"""

DOCUMENT_COLUMNS = "id, name, stored_name, page_count, chunk_count, created_at"


def db_path() -> Path:
    return Path(settings.data_dir) / "app.db"


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        has_fts = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'chunks_fts'").fetchone()
        if not has_fts:
            conn.executescript(FTS_SCHEMA)
        conn.executescript(SCHEMA)
        if not has_fts:
            conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES ('rebuild')")


def insert_document(document: dict, pages: list[Page], chunks: list[Chunk]) -> None:
    with connect() as conn:
        conn.execute(
            f"INSERT INTO documents ({DOCUMENT_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?)",
            tuple(document[key] for key in DOCUMENT_COLUMNS.split(", ")),
        )
        conn.executemany(
            "INSERT INTO pages (document_id, page, raw_text, text) VALUES (?, ?, ?, ?)",
            [(document["id"], p.number, p.raw_text, p.text) for p in pages],
        )
        conn.executemany(
            "INSERT INTO chunks (id, document_id, document_name, page, position, text) VALUES (?, ?, ?, ?, ?, ?)",
            [(c.id, c.document_id, c.document_name, c.page, i, c.text) for i, c in enumerate(chunks)],
        )


def list_documents() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(f"SELECT {DOCUMENT_COLUMNS} FROM documents ORDER BY created_at DESC").fetchall()
    return [dict(row) for row in rows]


def get_document(document_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(f"SELECT {DOCUMENT_COLUMNS} FROM documents WHERE id = ?", (document_id,)).fetchone()
    return dict(row) if row else None


def get_chunks(chunk_ids: list[str]) -> dict[str, dict]:
    if not chunk_ids:
        return {}
    placeholders = ", ".join("?" for _ in chunk_ids)
    with connect() as conn:
        rows = conn.execute(
            f"SELECT id, document_id, document_name, page, text FROM chunks WHERE id IN ({placeholders})",
            chunk_ids,
        ).fetchall()
    return {row["id"]: dict(row) for row in rows}


def delete_document(document_id: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
