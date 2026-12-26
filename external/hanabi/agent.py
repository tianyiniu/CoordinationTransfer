import json, re

CHOSEN_RE = re.compile(r"Chosen\s+Move\s+Number\s*:\s*\[?\s*(\d+)", re.I)
RATING_RE = re.compile(r"Move\s+(\d+)\s*(?:\([^)]*\))?\s*:\s*(-?\d*\.?\d+)", re.I)
FALLBACK_INT_RE = re.compile(r"\b(\d{1,3})\b")


def extract_json_object(text: str):
    """Return the first decodable JSON object, tolerating fences or leading prose."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def parse_details(text: str, n_moves: int, *, allow_numeric_fallback: bool = True) -> dict:
    """Parse either the Watson/Sherlock text contract or Mycroft JSON contract."""
    obj = extract_json_object(text)
    ratings = {}
    idx = None
    if obj is not None:
        action = obj.get("action")
        if isinstance(action, int) and not isinstance(action, bool):
            idx = action if 0 <= action < n_moves else None
        raw_ratings = obj.get("move_ratings")
        if isinstance(raw_ratings, list):
            for item in raw_ratings:
                if not isinstance(item, dict):
                    continue
                try:
                    move_idx, value = int(item["action"]), float(item["rating"])
                except (KeyError, TypeError, ValueError):
                    continue
                if 0 <= move_idx < n_moves:
                    ratings[move_idx] = value
        # Once a JSON object is present, never guess an action from unrelated integers
        # in ratings or deduction fields. A missing/invalid action is a format failure.
        return {"index": idx, "ratings": ratings, "used_fallback": False,
                "json_valid": True, "deduction": obj.get("deduction")}

    # Watson/Sherlock's labelled text response.
    mr = re.search(r"Move Ratings\s*:(.*?)(?:Chosen\s+Move|$)", text, re.I | re.S)
    if mr:
        for i, v in RATING_RE.findall(mr.group(1)):
            try:
                ratings[int(i)] = float(v)
            except ValueError:
                pass
    m = CHOSEN_RE.search(text)
    if m:
        candidate = int(m.group(1))
        idx = candidate if 0 <= candidate < n_moves else None
        return {"index": idx, "ratings": ratings, "used_fallback": False,
                "json_valid": obj is not None,
                "deduction": obj.get("deduction") if obj else None}

    if not allow_numeric_fallback:
        return {"index": None, "ratings": ratings, "used_fallback": False,
                "json_valid": False, "deduction": None}

    tail = text[-200:]
    candidates = [int(x) for x in FALLBACK_INT_RE.findall(tail) if 0 <= int(x) < n_moves]
    return {"index": candidates[-1] if candidates else None, "ratings": ratings,
            "used_fallback": True, "json_valid": obj is not None,
            "deduction": obj.get("deduction") if obj else None}
