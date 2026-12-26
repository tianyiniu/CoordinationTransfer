from __future__ import annotations

import json
from typing import Any, Protocol




Message = dict[str, str]


class ModelClient(Protocol):
    """Minimal interface needed by HiddenBench."""

    model_name: str

    def chat(self, messages: list[Message]) -> str:
        """Return a free-form assistant message."""

    def chat_json(self, messages: list[Message], schema: dict[str, Any]) -> dict[str, Any]:
        """Return a JSON object matching the requested schema as closely as possible."""


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract the first balanced JSON object from model text."""

    try:
        # strict=False: accept raw line breaks and tabs inside strings (GPT-OSS writes them in vote reasons).
        parsed = json.loads(text, strict=False)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in model response")

    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : index + 1], strict=False)
    raise ValueError("Unbalanced JSON object in model response")
