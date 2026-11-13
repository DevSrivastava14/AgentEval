"""Parse one complete judge response into a Pydantic schema.

A response is accepted only when the whole document is the schema. A single
Markdown fence may wrap that document. JSON embedded in prose is not extracted.
"""

from __future__ import annotations

import json

from pydantic import BaseModel

# One request, then one correction. This is not the HTTP client's max_retries.
SCHEMA_RESPONSE_ATTEMPTS = 2


class SchemaResponseError(ValueError):
    """The judge did not return the requested schema after the bounded attempts."""


def schema_document(content: str | None) -> str:
    """Return the JSON document when the response is entirely that document."""
    text = (content or "").strip()
    if text == "":
        raise json.JSONDecodeError("Empty response", content or "", 0)
    if text.startswith("```"):
        lines = text.splitlines()
        opener = lines[0].strip()
        tag = opener[3:].strip().lower()
        if (
            len(lines) >= 2
            and lines[-1].strip() == "```"
            and tag in {"", "json"}
        ):
            body = "\n".join(lines[1:-1]).strip()
            if body == "":
                raise json.JSONDecodeError("Empty fenced response", text, 0)
            return body
    return text


def parse_schema_response(content: str | None, schema: type[BaseModel]):
    """Validate one complete response. Known Verdicts shape is normalized."""
    data = json.loads(schema_document(content))
    if (
        schema.__name__ == "Verdicts"
        and isinstance(data, dict)
        and "verdict" in data
        and "verdicts" not in data
    ):
        data = {"verdicts": [data]}
    return schema.model_validate(data)


def schema_failure(schema: type[BaseModel], content: str | None, exc: Exception) -> SchemaResponseError:
    """Build the error stored on a metric. The parser exception stays attached."""
    preview = (content or "").strip().replace("\n", " ")[:180]
    return SchemaResponseError(
        f"Nemotron returned invalid JSON for {schema.__name__} "
        f"after {SCHEMA_RESPONSE_ATTEMPTS} attempts: "
        f"{type(exc).__name__}: {exc}. Response preview: {preview!r}"
    )


def is_schema_failure(exc: BaseException) -> bool:
    return isinstance(exc, SchemaResponseError) or type(exc).__name__ == "SchemaResponseError"
