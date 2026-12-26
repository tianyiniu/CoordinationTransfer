"""Single-stage driver for the six coordination tasks."""

import argparse
import asyncio
import hashlib
import inspect
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from statistics import mean

from model_registry import ROOT, apply_effort, manifest, plan
from openai import OpenAI
import confirmation
import mutations
import q9_reflector
import reflector_examples

GAMES = ("calbench", "hanabi")
AGENTSNET = ("matching", "coloring", "vertex_cover")
TASKS = ("hiddenbench", *AGENTSNET, *GAMES)
ZERO = os.getenv("CT_METHOD") == "zero-shot"
OPERATORS = () if ZERO else mutations.schedule()


def zero_skill(task, folder, models, stage):
    if ZERO:
        import zero_shot

        return zero_shot.prepare(task, folder, models, stage)


def output_folder(stage, task, folder, models):
    if stage != "final":
        return folder
    # Keep the original selection, test results and resume manifest intact.
    dest = folder / "final"
    manifest(dest, task=task, final=asdict(models["final"]))
    return dest


def validate(folder, task, module_limits, data, prompt, stage, protocol="original"):
    limits = list(mutations.LIMITS["agentsnet" if task in AGENTSNET else task])
    if list(module_limits) != limits:
        raise ValueError(f"Expected the {limits[0]} rules / {limits[1]} words prompt for {task}")
    path = folder / "pipeline.json"
    if ZERO:
        import zero_shot

        prompt += inspect.getsource(zero_shot)
    fingerprint = hashlib.sha256(prompt.encode()).hexdigest()
    operators = OPERATORS
    if stage != "check" or path.exists():
        manifest(
            folder,
            task=task,
            limits=limits,
            protocol=protocol,
            operators=list(operators),
            confirmation=None if ZERO else "full search split x2, strict discovery score gain over parent",
            prompt=fingerprint,
            data=hashlib.sha256(json.dumps(data).encode()).hexdigest(),
        )
    if stage == "check" and ZERO:
        print(f"{task} zero-shot, up to {limits[0]} rules of {limits[1]} words, {protocol} I/O")
    elif stage == "check":
        print(
            f"{task} ready, {limits[0]} rules of at most {limits[1]} words each, {protocol} I/O, confirmation enabled, "
            f"{len(operators)} iterations ({operators.count('local')} local edits, {operators.count('restart')} restarts), "
            "one retry on invalid output"
        )
    return operators


def source(*parts):
    return "\n".join(
        inspect.getsource(p) for p in (confirmation, mutations, q9_reflector, reflector_examples, *parts)
    )


def search_result(state):
    if len(state["iters"]) != len(OPERATORS):
        raise RuntimeError("Incomplete discovery. Check the run log and budget.")
    return f"{len(OPERATORS)} iterations, {len(state['cands']) - 1} accepted candidates"


def selection_result(selected):
    return "Selected " + selected["finalist"] if selected["finalist"] else "No positive dev gain. No finalist."


def test_result(target, baseline, skill):
    return f"{target.label} on 30 tasks x 3 repeats. Skill {mean(skill.values()):.1%}, baseline {mean(baseline.values()):.1%}"


def baseline_result(target, scores):
    return f"No finalist. {target.label} without a skill on {len(scores)} tasks x 3 repeats. {mean(scores.values()):.1%}"


def hiddenbench(stage, folder, models):
    sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
    import hb
    import hb_pipeline as hp

    split = hp.jload(ROOT / "data/hiddenbench.json")
    ids = [i for s in ("search", "select", "test") for i in split[s]]
    if (
        len(ids) != len(set(ids))
        or set(ids) != set(hb.BENCH)
        or [len(split[s]) for s in ("search", "select", "test")] != [20, 15, 30]
    ):
        raise ValueError("Invalid HiddenBench splits")
    config = source(hp, hb, hb.sim) + (ROOT / "data/benchmark.json").read_text()
    config += "".join(
        p.read_text() for p in sorted((ROOT / "external/hiddenbench/hiddenbench/prompts").glob("*.txt"))
    )
    operators = validate(folder, "hiddenbench", (hp.MAX_RULES, hp.MAX_WORDS), split, config, stage)
    zero = zero_skill("hiddenbench", folder, models, stage)
    if stage == "check":
        return
    if ZERO and stage == "discover":
        return "Wrote skill.json"
    dest = output_folder(stage, "hiddenbench", folder, models)
    hp.OUT = folder
    hb.RUNS = dest / "runs"
    if stage == "discover":
        hp.jsave(folder / "splits.json", split)
    agent = models["agent"]
    if stage == "discover":
        hp.search(agent.key, agent, models["reflector"], operators)
        return search_result(hp.jload(folder / "state.json"))
    if stage == "select":
        hp.select(agent.key, models["selection"])
        return selection_result(hp.jload(folder / "selection.json"))

    target = models[stage]
    keys = hp.keys(split["test"], hp.TEST_REPS)
    if ZERO:
        winner, rules = zero["finalist"], zero["rules"]
    else:
        selected = hp.jload(folder / "selection.json")
        winner = selected["finalist"]
        if not winner:
            result = dict(status="no finalist", finalist=None, target=target.name)
            if stage == "transfer":
                scores = hp.per_task(hb.run_batch(target.key, "hidden", hp.ROUNDS, "", keys, model=target))
                result.update(per_task=dict(baseline=scores), accuracy=dict(baseline=mean(scores.values())))
            hp.jsave(dest / "test.json", result)
            return baseline_result(target, scores) if stage == "transfer" else "Skipped transfer. No finalist."
        candidate = selected["results"][winner]
        rules = candidate["rules"]
        if candidate["gain"] <= 0 or hp.jload(folder / "discovery.json")["cands"][winner]["rules"] != rules:
            raise RuntimeError("Inconsistent selection")
    result = dict(finalist=winner, target=target.name, rules=rules)
    arms = {}
    for label, text in [("baseline", ""), ("skill", hp.render(rules))]:
        hp.check_budget(hp.HARD_CAP)
        arms[label] = hb.run_batch(target.key, "hidden", hp.ROUNDS, text, keys, model=target)
    result["per_task"] = {k: hp.per_task(v) for k, v in arms.items()}
    result["accuracy"] = {label: mean(scores.values()) for label, scores in result["per_task"].items()}
    gain, low, high = hp.paired(arms["skill"], arms["baseline"])
    result.update(gain=gain, gain_ci=[low, high])
    hp.jsave(dest / "test.json", result)
    return test_result(target, **result["per_task"])


async def agentsnet(stage, task, folder, models):
    import agentsnet_iterative as an

    data = an.graphs()
    an.validate_graphs(data)
    prompt = source(an, an.protocol, an.lmp, an.utils)
    operators = validate(folder, task, (an.MAX_RULES, an.MAX_WORDS), data, prompt, stage, an.protocol.VERSION)
    zero = zero_skill(task, folder, models, stage)
    if stage == "check":
        return (
            f"{task} discovery on node accuracy (3 graphs), selection and test on solve rate"
            if not ZERO
            else None
        )
    if ZERO and stage == "discover":
        return "Wrote skill.json"
    dest = output_folder(stage, task, folder, models)
    agent = models[dict(discover="agent", select="selection").get(stage, stage)]
    reflector = models["reflector"]
    workers = int(os.getenv("AN_WORKERS", "16"))
    asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=workers * 8 + 8))
    exp = an.Experiment(task, workers, reflector, agent=agent, folder=dest, stable_io=True)
    if stage == "discover":
        exp.client = (
            q9_reflector.client(reflector)
            if reflector.local
            else OpenAI(api_key=reflector.api_key(), base_url=reflector.url, timeout=600, max_retries=6)
        )
        await exp.discover(operators)
        return search_result(an.read(folder / "discovery.json"))
    if stage == "select":
        await exp.select()
        return selection_result(an.read(folder / "selection.json"))
    if ZERO:
        await exp.test_skill([agent.key], zero["finalist"], zero["rules"], zero["digest"])
    else:
        await exp.transfer(teams=[agent.key], selection_dir=folder)
    results = an.read(dest / "test.json")
    if not results.get("finalist"):
        if stage == "final":
            return "Skipped transfer. No finalist."
        keys = exp.keys("test")
        scores, eps = await exp.evaluate([], keys, 3)
        results[agent.key] = dict(
            diagnostics=dict(baseline=an.diagnostics(eps, keys, 3)), per_graph=dict(baseline=scores)
        )
        an.save(dest / "test.json", results)
        return baseline_result(agent, scores)
    return test_result(agent, **results[agent.key]["per_graph"])


def games(stage, task, folder, models):
    import game_rollouts as gr
    import game_search as gs

    runner, data = gr.load(task)
    if task == "calbench":
        from calendar_game import game, prompts, calendar
        from calendar_game.clients import llm

        engine = (game, prompts, calendar, llm)
    else:
        import scaffolds

        engine = (scaffolds, runner.parse_details, runner.engine)
    config = source(gs, gr, gr.traces, runner, *engine)
    if task == "calbench":
        banks = ROOT / "external/calbench/tasks/label_banks"
        config += "".join((banks / f"{name}_bank_v1.json").read_text() for name in ("meeting", "errand"))
    # The order of seeds within the file affects the seeded minibatch draws.
    config += json.dumps({s: list(rows) for s, rows in data.items()})
    if not (folder / "pipeline.json").exists() and (
        stage not in ("check", "discover") or (folder / "runs").exists() or any(folder.glob("*.json"))
    ):
        raise RuntimeError(f"Missing discovery manifest in {folder}. Start discovery in a fresh directory.")
    operators = validate(
        folder,
        task,
        gs.LIMITS[task],
        data,
        config,
        stage,
        "calendar-team" if task == "calbench" else "sherlock-3p",
    )
    zero = zero_skill(task, folder, models, stage)
    if ZERO and stage in ("check", "discover"):
        return "Wrote skill.json" if stage == "discover" else None
    dest = output_folder(stage, task, folder, models)
    model = models[dict(check="agent", discover="agent", select="selection").get(stage, stage)]
    rollouts = gr.Rollouts(task, runner, data, dest, model)
    exp = gs.Experiment(folder, rollouts, models["reflector"])
    if stage == "check":
        return (
            f"{task} discovery on {exp.search} ({exp.batch}-scenario screen), selection and test on {exp.primary}, "
            f"{rollouts.workers} local workers, "
        ) + ", ".join(f"{s} {len(data[s])} x {reps}" for s, reps in gr.REPEATS.items())
    if stage == "discover":
        gs.save(folder / "splits.json", {s: list(rows) for s, rows in data.items()})
        return search_result(exp.discover(operators))
    if stage == "select":
        return selection_result(exp.select())
    result = exp.test_skill(zero) if ZERO else exp.transfer()
    if not result["finalist"]:
        if stage == "final":
            return "Skipped transfer. No finalist."
        if "metrics" not in result:
            rows = exp.evaluate([], "test")
            result["metrics"] = {}
            for m in exp.metrics:
                scores = gs.by_task(rows, m)
                result["metrics"][m] = dict(
                    per_task=dict(baseline=scores), tasks=len(scores), baseline=mean(scores.values())
                )
            gs.save(dest / "test.json", result)
        scores = result["metrics"][exp.primary]
        unit = "HLE baseline {:.2f}/25" if task == "hanabi" else "Gated baseline {:.3f} (0-2)"
        return (
            f"No finalist. {model.label} without a skill on {scores['tasks']} tasks x {result['repeats']} repeats. "
            + unit.format(scores["baseline"])
        )
    scores = result["metrics"][exp.primary]
    summary = f"{model.label} on {scores['tasks']} tasks x {result['repeats']} repeats. "
    if task == "hanabi":
        return summary + f"HLE skill {scores['skill']:.2f}/25, baseline {scores['baseline']:.2f}/25"
    five = result["metrics"]["all_five"]
    return (
        summary + f"Gated score skill {scores['skill']:.3f}, baseline {scores['baseline']:.3f} (0-2). "
        f"All five skill {five['skill']:.1%}, baseline {five['baseline']:.1%}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["check", "discover", "select", "transfer", "final"])
    parser.add_argument("task", choices=TASKS)
    args = parser.parse_args()
    if ZERO and args.stage == "select":
        parser.error("Zero-shot has no selection stage")
    folder = ROOT / os.environ["SEARCH_OUT"] / args.task
    models = plan(include_final=args.stage == "final")
    apply_effort(models.values())
    if args.task == "hiddenbench":
        message = hiddenbench(args.stage, folder, models)
    elif args.task in GAMES:
        message = games(args.stage, args.task, folder, models)
    else:
        message = asyncio.run(agentsnet(args.stage, args.task, folder, models))
    if message:
        print(message)


if __name__ == "__main__":
    main()
