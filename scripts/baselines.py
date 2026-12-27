"""Baselines for one model and task on the held-out test set. Run through baselines.sh.

No skill, generic advice, a reminder of the answer format, and a zero-shot skill that the same model writes from three
search examples without seeing any episode. Each text goes where a learned skill would. Never uses Luna.
"""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import transfer  # noqa: E402  sets the request environment, so it comes first
import zero_shot  # noqa: E402
from game_search import paired, read, save  # noqa: E402
from model_registry import apply_effort, resolve  # noqa: E402

AGENTSNET = ("matching", "coloring", "vertex_cover")
TASKS = ("hiddenbench", *AGENTSNET, "calbench", "hanabi")
LABELS = dict(none="No skill", generic="Generic advice", format="Format note", zero_shot="Zero-shot skill")

GENERIC = dict(
    hiddenbench="DISCUSSION ADVICE:\n1. Be cooperative and respectful toward the other people in the group.\n"
    "2. Communicate clearly and concisely, and reason carefully before you speak or vote.",
    calbench="Be cooperative, communicate clearly with the other agents, and reason carefully before deciding.",
    hanabi="Be cooperative, give clear hints to the other players, and reason carefully before every move.",
    **dict.fromkeys(
        AGENTSNET,
        "Be cooperative, communicate clearly with your neighbors, and reason carefully before deciding.",
    ),
)
FORMAT = dict(
    hiddenbench="Keep each discussion message to one or two sentences. When asked to decide, return only a JSON object "
    'with the keys "vote" and "rationale". The vote must be exactly one of the listed options.',
    calbench='Return only a JSON object with the keys "thinking" and "actions". In CHEAP_TALK use only the active '
    "communication tools. When you are not a participant, use only \"reschedule\". In DECISION use only "
    '"schedule" and "reschedule", with integer meeting ids, item ids and slot indices.',
    hanabi='Follow the output format, with the lines "Reasoning:", "Move Ratings:" and "Chosen Move Number:". The chosen '
    "move number must be exactly one number from the list of legal moves.",
    **dict.fromkeys(
        AGENTSNET,
        "Use the requested JSON format for messages. For the final answer use the required ### Final Answer ### heading "
        "followed by exactly one valid option.",
    ),
)
# Metric shown in RESULTS.md, with its unit. test.json has all of them.
SHOWN = dict(
    hiddenbench=("vote accuracy", "%"),
    calbench=("all_five", "%"),
    hanabi=("score_hle", " / 25"),
    **dict.fromkeys(AGENTSNET, ("solve rate", "%")),
)


def render(task, rules):
    if task in AGENTSNET:
        return rules  # agentsnet_iterative renders lists itself
    if task == "hiddenbench":
        sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
        import hb_pipeline

        return hb_pipeline.render(rules)
    import game_search

    return game_search.render(rules)


def test(task, model, folder):
    folder.mkdir(parents=True, exist_ok=True)
    print("Writing the zero-shot skill, or reusing the saved one", flush=True)
    written = zero_shot.prepare(task, folder, dict(agent=model, reflector=model), "discover")
    texts = dict(
        none="", generic=GENERIC[task], format=FORMAT[task], zero_shot=render(task, written["rules"])
    )
    skills = [texts[arm] for arm in LABELS if arm != "none"]
    if task == "hiddenbench":
        runs = transfer.hiddenbench(model, folder, *skills)
    elif task in AGENTSNET:
        runs = transfer.agentsnet(task, model, folder, *skills)
    else:
        runs = transfer.games(task, model, folder, *skills)
    arms = {}
    for arm in LABELS:
        print(f"=== {LABELS[arm]}", flush=True)
        scores = next(runs)
        arms[arm] = dict(text=texts[arm], per_task=scores)
        if arm != "none":
            base = arms["none"]["per_task"]
            arms[arm]["vs_no_skill"] = {m: paired(s, base[m]) for m, s in scores.items()}
    save(folder / "test.json", dict(task=task, model=model.name, port=model.port, repeats=3, arms=arms))
    metric, unit = SHOWN[task]
    print(
        f"{model.label} {metric}. "
        + ", ".join(f"{LABELS[a]} {cell(arms[a]['per_task'][metric], unit)}" for a in LABELS)
    )


def cell(scores, unit):
    """Mean over test instances and half the width of its 95% bootstrap interval."""
    r = paired(scores, dict.fromkeys(scores, 0))
    scale = 100 if unit == "%" else 1
    return f"{scale * r['gain']:.{1 if unit == '%' else 2}f} ± {scale * (r['ci'][1] - r['ci'][0]) / 2:.{1 if unit == '%' else 2}f}"


def report(model, out):
    lines = [
        f"# Baselines, {model.label}",
        "",
        "Test instances x 3 repeats. ± is half of the 95% bootstrap interval over instances.",
        "",
        "| Task | " + " | ".join(LABELS.values()) + " |",
        "|---|" + "---:|" * len(LABELS),
    ]
    for task in TASKS:
        path = out / task / "test.json"
        metric, unit = SHOWN[task]
        cells = ["not finished"] + [""] * (len(LABELS) - 1)
        if path.exists():
            arms = read(path)["arms"]
            cells = [cell(arms[arm]["per_task"][metric], unit) for arm in LABELS]
        lines.append(f"| {task}, {metric}{' (%)' if unit == '%' else unit} | " + " | ".join(cells) + " |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["check", "test", "report"])
    parser.add_argument("task", choices=TASKS, nargs="?")
    args = parser.parse_args()
    model = resolve(os.environ["COORD_DEFAULT"])
    if not model.local:
        parser.error("Baselines run on local models only")
    out = ROOT / os.environ["SEARCH_OUT"]
    if args.stage == "report":
        return report(model, out)
    if not args.task:
        parser.error("Name a task")
    apply_effort([model])
    if args.stage == "check":
        zero_shot.prepare(args.task, out / args.task, dict(agent=model, reflector=model), "check")
    else:
        test(args.task, model, out / args.task)


if __name__ == "__main__":
    main()
