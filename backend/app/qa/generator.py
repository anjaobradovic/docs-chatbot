import json

import openai

from app.config import settings
from app.openai_client import OpenAIServiceError, get_client

SYSTEM_PROMPT = """You answer questions using only the document excerpts provided by the user.

Rules:
- Answer only from the given excerpts. Do not use outside knowledge.
- If the answer is not in the excerpts, say so in "answer", set "found" to false and return no citations.
- Every claim in the answer must be supported by at least one citation.
- Each citation has the id of the excerpt it comes from and a quote from that excerpt.
- Quotes must be copied verbatim from the excerpt, character for character.
- Quotes must be short: one or two sentences.
- Do not paraphrase, summarize, shorten or join text inside a quote, and never use an ellipsis.
- Answer in the same language as the question."""


def _schema(chunk_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "answer": {"type": "string"},
            "found": {"type": "boolean"},
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "chunk_id": {"type": "string", "enum": chunk_ids},
                        "quote": {"type": "string"},
                    },
                    "required": ["chunk_id", "quote"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["answer", "found", "citations"],
        "additionalProperties": False,
    }


def _format_excerpts(chunks: list[dict]) -> str:
    return "\n\n".join(
        f'<excerpt id="{chunk["id"]}" document="{chunk["document_name"]}" page="{chunk["page"]}">\n'
        f'{chunk["text"]}\n</excerpt>'
        for chunk in chunks
    )


def generate_answer(question: str, chunks: list[dict]) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Excerpts:\n\n{_format_excerpts(chunks)}\n\nQuestion: {question}"},
    ]
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "cited_answer", "strict": True, "schema": _schema([c["id"] for c in chunks])},
    }
    try:
        response = get_client().chat.completions.create(
            model=settings.chat_model,
            messages=messages,
            response_format=response_format,
            temperature=0,
        )
    except openai.OpenAIError as exc:
        raise OpenAIServiceError(f"Answer generation failed: {exc}") from exc
    message = response.choices[0].message
    if message.refusal or not message.content:
        return {"answer": "", "found": False, "citations": []}
    try:
        return json.loads(message.content)
    except json.JSONDecodeError as exc:
        raise OpenAIServiceError("The model returned an invalid response.") from exc
