"""Local reflector for both benchmarks. Uses the same edit fields as Luna.
The reflector thinks before answering (Luna's reflector also reasoned); team agents keep thinking off.
vLLM's qwen3 reasoning parser applies the JSON schema only to the answer after the reasoning."""

from openai import OpenAI

from model_registry import MODELS

DEFAULT = MODELS["q9"]
MAX_TOKENS = 32768  # reasoning plus answer; a test call used about 6,700
EDIT = {
    "type": "object",
    "properties": {
        "analysis": {"type": "string"},
        "op": {"type": "string", "enum": ["add", "replace", "remove"]},
        "index": {"type": ["integer", "null"]},
        "rule": {"type": ["string", "null"]},
    },
    "required": ["analysis", "op", "index", "rule"],
    "additionalProperties": False,
}
SKILL = {
    "type": "object",
    "properties": {
        "analysis": {"type": "string"},
        "rules": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["analysis", "rules"],
    "additionalProperties": False,
}


def client(model=DEFAULT):
    local = OpenAI(api_key="local", base_url=model.url, timeout=1800)
    if model.name not in [m.id for m in local.models.list()]:
        raise RuntimeError(f"Expected {model.name} at {model.url}")
    return local


def propose(local, prompt, model=DEFAULT, *, operator="local"):
    schema = {"name": "edit", "schema": EDIT} if operator == "local" else {"name": "skill", "schema": SKILL}
    return local.chat.completions.create(
        model=model.name,
        messages=[dict(role="user", content=prompt)],
        max_tokens=MAX_TOKENS,
        extra_body={"chat_template_kwargs": {"enable_thinking": True}},
        response_format={"type": "json_schema", "json_schema": schema},
    )


def reasoning(resp):
    """Reasoning text returned by vLLM, or '' if absent."""
    extra = resp.choices[0].message.model_extra or {}
    return extra.get("reasoning") or extra.get("reasoning_content") or ""
