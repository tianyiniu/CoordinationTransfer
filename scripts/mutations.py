"""Shared discovery operators. The schedule has its own RNG, independent of parent and minibatch draws."""

import json
import random
import re


ITERATIONS = 15
# Skill limits per benchmark as (rules, words per rule). HiddenBench keeps the 5 x 60 limits of its best
# transfer run. The other benchmarks use the 10 x 100 default. Every rule needs at least MIN_WORDS words.
LIMITS = {"hiddenbench": (5, 60), "agentsnet": (10, 100), "calbench": (10, 100), "hanabi": (10, 100)}
MIN_WORDS = 5
RESTART_P = 0.2
LEADING_MARK = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+")  # '1. ', '2) ', '- ', '* ', bullet


def plain(rule):
    """Rule text without a leading list number or bullet (the skill numbers rules itself)."""
    return LEADING_MARK.sub("", rule.strip(), count=1).strip()


def schedule(seed=2026):
    # Each iteration is independently a restart with probability RESTART_P, otherwise a local edit.
    rng = random.Random(seed)
    return tuple("restart" if rng.random() < RESTART_P else "local" for _ in range(ITERATIONS))


def parents(candidates, operator):
    if operator == "restart":
        return {"c0": candidates["c0"]}
    if operator != "local":
        raise ValueError(f"Unknown mutation operator {operator}")
    return candidates


def instruction(operator, rules):
    if operator == "restart":
        if rules:
            raise ValueError("Restarts must use no-skill rollouts")
        return (
            "Design a new coordination strategy from scratch based on these no-skill rollouts. "
            "Return the complete set of rules. Use as few rules as necessary. "
            "Each rule must contribute a distinct and useful behavior."
        )
    raise ValueError("Local edits use the original single-edit instruction")


def requirements(max_rules, max_words):
    return f"""Put your explanation only in "analysis". In at most 120 words, identify the recurring failure, explain how the proposal addresses it and verify that each agent can execute it with the available information. Do not put rule text, nested JSON or formatting commentary in "analysis".
Each rule must contain {MIN_WORDS} to {max_words} words. The complete skill may contain at most {max_rules} rules."""


def edit_output(max_rules, max_words):
    return requirements(max_rules, max_words) + EDIT_FORMAT


def skill_output(max_rules, max_words):
    return requirements(max_rules, max_words) + SKILL_FORMAT


EDIT_FORMAT = """
Set "op" to "add", "replace" or "remove". For add or replace, put the complete text of exactly one new rule only in "rule". For remove, set "rule" to null.
Set "index" to the 1-based rule number for replace or remove, and null for add.
Return only one JSON object. Example for add:
{
  "analysis": "<your explanation>",
  "op": "add",
  "index": null,
  "rule": "<complete text of the new rule>"
}"""

SKILL_FORMAT = """
Put ALL proposed rules only in the "rules" array. Each element must be a separate string containing exactly one complete, executable rule. Use as few rules as necessary.
Return only one JSON object. The example illustrates the format. Choose the number of rules yourself.
{
  "analysis": "<your explanation>",
  "rules": ["<first complete rule>", "<second complete rule>"]
}"""


def propose_with_retry(path, save, prompt, identity, request, validate):
    """Replay saved attempts, drawing at most one fresh response after an invalid output."""
    key = dict(identity, prompt=prompt)
    previous = None
    if path.exists():
        saved = json.loads(path.read_text())
        if any(saved.get(k) != v for k, v in key.items()):
            raise RuntimeError(f"Cached proposal has different settings or prompt: {path}")
        if saved["attempt"] == 2 or not saved["validation_error"]:
            return saved
        previous = saved
    while True:
        # request receives only the original prompt, even on the second attempt.
        result = request(prompt)
        try:
            edit = json.loads(result["raw"])
        except (TypeError, json.JSONDecodeError):
            edit, error = {}, f"unparsable reflector output (finish={result['finish']})"
        else:
            if isinstance(edit, dict):
                error = validate(edit)
            else:
                edit, error = {}, "reflector output is not a JSON object"
        record = dict(key, **result, edit=edit, validation_error=error, attempt=2 if previous else 1)
        if previous:
            record["first_attempt"] = {k: v for k, v in previous.items() if k not in key}
        # Persist an invalid first response before requesting its replacement.
        save(path, record)
        if previous or not error:
            return record
        previous = record


def apply(rules, edit, operator):
    """Construct the complete candidate before checking task-specific constraints."""
    if not isinstance(edit, dict):
        return None
    if operator == "restart":
        items = edit.get("rules")
        if not isinstance(items, list) or not items or not all(isinstance(r, str) for r in items):
            return None
        return [plain(r) for r in items]
    if operator != "local":
        raise ValueError(f"Unknown mutation operator {operator}")
    new = list(rules)
    op, idx, rule = edit.get("op"), edit.get("index"), edit.get("rule")
    if isinstance(idx, str) and idx.strip().isdecimal():
        idx = int(idx)
    if op == "remove" and type(idx) is int and 1 <= idx <= len(new):
        new.pop(idx - 1)
    elif not isinstance(rule, str) or not plain(rule):
        return None
    elif op == "add":
        new.append(plain(rule))
    elif op == "replace" and type(idx) is int and 1 <= idx <= len(new):
        new[idx - 1] = plain(rule)
    else:
        return None
    return new
