"""Setup checks, Luna tests and the report for skillopt.sh. SKILLOPT_TASKS picks the tasks."""

import hashlib
import json
import math
import os
import sys

from coord_adapter import (
    ADAPTERS,
    BATCHES,
    BENCH,
    ROOT,
    CoordDataLoader,
    comparison_chars,
    items_for,
    plan,
    run_episodes,
    scaled_options,
    split_ids,
)
from model_registry import manifest
from game_traces import HANABI, REFLECTOR_MSG_CHARS
import random

OUT = ROOT / os.environ["SKILLOPT_OUT"]


def mean(xs):
    return sum(xs) / len(xs)


def ci(per_task, B=10000, seed=0):
    v = list(per_task.values())
    rng = random.Random(seed)
    bs = sorted(mean([rng.choice(v) for _ in v]) for _ in range(B))
    return mean(v), bs[int(0.025 * B)], bs[int(0.975 * B) - 1]


def by_task(rows):
    d = {}
    for r in rows:
        d.setdefault(str(r["task"]), []).append(r["hard"])
    return {k: mean(v) for k, v in d.items()}


if os.getenv("SKILLOPT_TASKS"):
    BATCHES = {bench: BATCHES[bench] for bench in os.environ["SKILLOPT_TASKS"].split()}
GAMES = ("calbench", "hanabi")
# Tasks with a paid Luna test after the local one, only with FINAL_PASS=1.
FINAL_TASKS = ("hiddenbench", "matching") if os.getenv("MATCHING_FINAL", "1") == "1" else ("hiddenbench",)
if os.getenv("FINAL_PASS") != "1":
    FINAL_TASKS = ()
FINAL_TASKS = tuple(bench for bench in FINAL_TASKS if bench in BATCHES)
MODELS = plan(include_final=bool(FINAL_TASKS))


def data_hash(bench):
    files = BENCH[bench]["splits"]
    if isinstance(files, dict):
        return {s: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for s, path in files.items()}
    return hashlib.sha256((ROOT / files).read_bytes()).hexdigest()


def check(online):
    sys.path.insert(0, str(ROOT / "external/skillopt/scripts"))
    import train
    from skillopt.engine.trainer import ReflACTTrainer  # noqa: F401

    agent, reflector = MODELS["agent"], MODELS["reflector"]
    for bench, batch in BATCHES.items():
        cfg = train.load_config(train.parse_args(scaled_options(bench)))
        expected = dict(
            env=f"coord_{bench}",
            out_root=str(OUT / bench / "train"),
            optimizer_backend="qwen_chat",
            target_backend="qwen_chat",
            optimizer_model=reflector.name,
            target_model=agent.name,
            qwen_chat_base_url=reflector.url,
            optimizer_qwen_chat_base_url=reflector.url,
            target_qwen_chat_base_url=agent.url,
            num_epochs=4,
            accumulation=1,
            train_size=0,
            batch_size=batch,
            use_gate=True,
            slow_update_gate_with_selection=True,
            eval_test=True,
            use_slow_update=True,
            use_meta_skill=True,
            slow_update_samples=20,
            sel_env_num=0,
            test_env_num=0,
            longitudinal_traj_char_budget=comparison_chars(bench, reflector),
        )
        for key, value in expected.items():
            if cfg.get(key) != value:
                raise ValueError(f"{bench} expected {key}={value!r}, got {cfg.get(key)!r}")
        if ADAPTERS[cfg["env"]].bench != bench:
            raise ValueError(f"Incorrect adapter for {bench}")
        splits = split_ids(bench)
        sizes = [batch, 18, 45] if bench == "calbench" else [batch, 15, 30]
        if [len(splits[s]) for s in ("train", "val", "test")] != sizes or (
            len(set().union(*splits.values())) != sum(sizes)
        ):
            raise ValueError(f"Unexpected or overlapping splits for {bench}")
        loader = CoordDataLoader(bench, seed=cfg["seed"])
        loader.setup(cfg)
        train_ids = {x["id"] for x in loader.train_items}
        for epoch in range(1, cfg["num_epochs"] + 1):
            batches = loader.plan_train_epoch(
                epoch=epoch, steps_per_epoch=2, accumulation=1, batch_size=batch, seed=cfg["seed"]
            )
            if (
                [b.batch_size for b in batches] != [batch, batch]
                or len(train_ids) != 2 * batch
                or {x["id"] for b in batches for x in b.payload} != train_ids
            ):
                raise ValueError(f"Bad training batches for {bench}, epoch {epoch}")
        print(
            f"{bench} — four epochs, two batches of {batch}, {len(loader.val_items)} dev episodes, "
            f"{len(loader.test_items)} test episodes per arm"
        )
    if online:
        for model in dict.fromkeys(MODELS.values()):
            model.check()
        for bench in BATCHES:
            settings = dict(hanabi=HANABI) if bench == "hanabi" else {}
            manifest(
                OUT / bench,
                schedule="scaled",
                data=data_hash(bench),
                setting=BENCH[bench]["setting"],
                message_chars=REFLECTOR_MSG_CHARS,
                comparison_chars=comparison_chars(bench, reflector),
                **settings,
            )


def saved_scores(bench, folder, skill, role="transfer"):
    request = json.loads((folder / "episodes_request.json").read_text())
    rows = json.loads((folder / "episodes_result.json").read_text())
    expected = {(x["task"], x["rep"]) for x in items_for(bench, "test")}
    actual = [[x["task"], x["rep"]] for x in rows]
    if (
        request["model"] != MODELS[role].key
        or request["port"] != MODELS[role].port
        or len(actual) != len(expected)
        or set(map(tuple, actual)) != expected
        or request["keys"] != actual
        or request["skill"].strip() != skill.strip()
    ):
        raise ValueError(f"Wrong skill or incomplete test coverage in {folder}")
    return by_task(rows)


def final(bench):
    if bench not in FINAL_TASKS:
        raise ValueError(f"No additional transfer scheduled for {bench}")
    train = OUT / bench / "train"
    skill = (train / "best_skill.md").read_text().strip()
    items = items_for(bench, "test")
    for name, text in [("baseline", ""), ("skill", skill)]:
        folder = OUT / bench / "final" / name
        run_episodes(bench, text, items, folder, final=True)
        scores = saved_scores(bench, folder, text, "final")
        print(f"{bench} {MODELS['final'].label} {name} {ci(scores)[0]:.1%}", flush=True)


def report(*, require_complete=False):
    lines = [
        "# Scaled SkillOpt",
        "",
        ", ".join(f"{role} = {model.name}" for role, model in MODELS.items()) + ".",
        "",
        "Selection uses four repeats per dev task. Test scores average three repeats per task. "
        "Brackets show 95% bootstrap intervals over tasks.",
        "",
    ]
    for bench, batch in BATCHES.items():
        run = OUT / bench / "train"
        if not (run / "summary.json").exists():
            if require_complete:
                raise RuntimeError(f"Missing training summary for {bench}")
            lines += [f"## {bench}", "", "Not finished.", ""]
            continue
        summary = json.loads((run / "summary.json").read_text())
        skill = (run / "best_skill.md").read_text()
        if (
            summary["config"]["env"] != f"coord_{bench}"
            or summary["total_steps"] != 8
            or summary["config"]["steps_per_epoch"] != 2
            or summary["config"]["batch_size"] != batch
        ):
            raise ValueError(f"Unexpected training schedule in {run}")
        scores = {
            "none": saved_scores(bench, run / "test_eval_baseline", ""),
            "skillopt": saved_scores(bench, run / "test_eval", skill),
        }
        title = {
            "hiddenbench": "HiddenBench vote accuracy",
            "calbench": "CalBench all five meetings scheduled",
            "hanabi": "Hanabi HLE score out of 25 (three players, Sherlock)",
        }.get(bench, f"AgentsNet {bench.replace('_', ' ')} solve rate")
        splits = split_ids(bench)
        lines += [
            f"## {title}",
            "",
            f"### {MODELS['transfer'].label}",
            "",
            f"{len(splits['val'])} dev tasks and {len(splits['test'])} test tasks.",
            "",
        ]
        if bench == "calbench":
            lines += [
                "| Condition | All five | Meetings scheduled | Mean excess cost on scheduled meetings | Gated score |",
                "|---|---:|---:|---:|---:|",
            ]
        elif bench == "hanabi":
            lines += ["| Condition | HLE score | Progress out of 25 | Lost all lives |", "|---|---:|---:|---:|"]
        else:
            lines += ["| Condition | Test score |", "|---|---:|"]
        for key, label, metric in [
            ("none", "No skill", "baseline_test_hard"),
            ("skillopt", "Scaled SkillOpt", "test_hard"),
        ]:
            avg, low, high = ci(scores[key])
            if not math.isclose(avg, summary[metric], abs_tol=1e-9):
                raise ValueError(f"Test scores disagree with {run / 'summary.json'}")
            if bench in GAMES:
                folder = run / ("test_eval_baseline" if key == "none" else "test_eval")
                rows = json.loads((folder / "episodes_result.json").read_text())
                soft = sum(r["soft"] for r in rows) / len(rows)
                if bench == "hanabi":
                    lost = sum(r["lost_on_lives"] for r in rows) / len(rows)
                    lines.append(
                        f"| {label} | {25 * avg:.2f} [{25 * low:.2f}, {25 * high:.2f}] | {25 * soft:.2f} | {lost:.1%} |"
                    )
                    continue
                gated = sum(r["gated"] for r in rows) / len(rows)
                cost = sum(r["excess_cost"] for r in rows) / len(rows)
                lines.append(
                    f"| {label} | {avg:.1%} [{low:.1%}, {high:.1%}] | {soft:.1%} | {cost:.2f} | {gated:.3f} |"
                )
            else:
                lines.append(f"| {label} | {avg:.1%} [{low:.1%}, {high:.1%}] |")
        delta = {k: v - scores["none"][k] for k, v in scores["skillopt"].items()}
        avg, low, high = ci(delta)
        dev = summary["best_selection_hard"]
        if bench == "hanabi":
            change = f"Paired change in HLE points {25 * avg:+.2f} [{25 * low:+.2f}, {25 * high:+.2f}]."
            dev_score = f"{25 * dev:.2f}/25"
        else:
            change = (
                f"Paired change in percentage points {100 * avg:+.1f} [{100 * low:+.1f}, {100 * high:+.1f}]."
            )
            dev_score = f"{dev:.1%}"
        lines += [
            "",
            change,
            f"Dev score {dev_score}. "
            f"[Selected document]({bench}/train/best_skill.md) contains {len(skill.split())} words.",
            "",
        ]
        if not skill.strip():
            lines += ["The no-skill baseline won selection. The exported skill is empty.", ""]
        folder = OUT / bench / "final"
        if bench in FINAL_TASKS and (require_complete or (folder / "skill/episodes_result.json").exists()):
            scores["final_baseline"] = saved_scores(bench, folder / "baseline", "", "final")
            scores["final_skill"] = saved_scores(bench, folder / "skill", skill, "final")
            lines += [f"### {MODELS['final'].label} transfer", "", "| Condition | Test score |", "|---|---:|"]
            for name, label in [("final_baseline", "No skill"), ("final_skill", "Scaled SkillOpt")]:
                avg, low, high = ci(scores[name])
                lines.append(f"| {label} | {avg:.1%} [{low:.1%}, {high:.1%}] |")
            avg, low, high = ci({k: v - scores["final_baseline"][k] for k, v in scores["final_skill"].items()})
            lines += [
                "",
                f"Paired change in percentage points {100 * avg:+.1f} [{100 * low:+.1f}, {100 * high:+.1f}].",
                "",
            ]
        (OUT / bench / "test.json").write_text(json.dumps(scores, indent=2) + "\n")
    text = "\n".join(lines)
    tmp = OUT / f"RESULTS.{os.getpid()}.tmp"
    tmp.write_text(text)
    tmp.replace(OUT / "RESULTS.md")
    print(text)


if __name__ == "__main__":
    if os.getenv("SKILLOPT_SCALED") != "1":
        raise SystemExit("Use skillopt.sh")
    if sys.argv[1] == "report":
        report(require_complete="--require-complete" in sys.argv[2:])
    elif sys.argv[1] == "final":
        final(sys.argv[2])
    else:
        check(online=sys.argv[1:] == ["preflight"])
