import re

from app import db

WORD = re.compile(r"\w+")


def to_fts_query(text: str) -> str:
    words = WORD.findall(text.lower())
    return " OR ".join(f'"{word}"' for word in dict.fromkeys(words))


def search(query: str, limit: int, document_ids: list[str] | None = None) -> list[str]:
    fts_query = to_fts_query(query)
    if not fts_query:
        return []
    sql = (
        "SELECT chunks.id FROM chunks_fts JOIN chunks ON chunks.rowid = chunks_fts.rowid "
        "WHERE chunks_fts MATCH ?"
    )
    params: list = [fts_query]
    if document_ids:
        sql += f" AND chunks.document_id IN ({', '.join('?' for _ in document_ids)})"
        params.extend(document_ids)
    sql += " ORDER BY bm25(chunks_fts) LIMIT ?"
    params.append(limit)
    with db.connect() as conn:
        return [row["id"] for row in conn.execute(sql, params)]
