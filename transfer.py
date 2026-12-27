"""Test a skill file on one model and one task, against no skill, on the held-out test set.

python3 transfer.py --skill my_skill.md --family gpt --model 120b --task hiddenbench

The file's text is given to every agent exactly as written. Rerun the same command to resume.
"""

import argparse
import asyncio
import fcntl
import hashlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
# Agents run without thinking and requests go straight to the chosen model, as in run.sh.
os.environ.update(HB_THINK="0", NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
for var in ("OPENAI_BASE_URL", "OPENAI_API_BASE"):
    os.environ.pop(var, None)

from env_check import CALLS, FAMILIES  # noqa: E402

FAMILIES = {**FAMILIES, "luna": {"luna": "luna"}}
OUT = ROOT / "outputs/transfer"


def hiddenbench(model, folder, *skills):
    sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
    import hb
    import hb_pipeline as hp

    play = hb.episode

    def episode(*args):
        run = play(*args)
        print(model.key, "scenario", run["task_id"], "repeat", run["rep"], f"{run['acc']:.0%} correct votes", flush=True)
        return run

    hb.RUNS, hb.episode = folder / "runs", episode
    keys = hp.keys(hp.splits()["test"], hp.TEST_REPS)
    for text in ("", *skills):
        hp.check_budget(hp.HARD_CAP)
        yield {"vote accuracy": hp.per_task(hb.run_batch(model.key, "hidden", hp.ROUNDS, text, keys, model=model))}


def agentsnet(task, model, folder, *skills):
    import agentsnet_iterative as an

    exp = an.Experiment(task, int(os.getenv("AN_WORKERS", "16")), agent=model, folder=folder, stable_io=True)
    keys = exp.keys("test")

    async def play(rules):
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(exp.workers * 8 + 8))
        exp.limit = asyncio.Semaphore(exp.workers)
        return await exp.evaluate(rules, keys, 3)

    for rules in ([], *skills):
        solved, episodes = asyncio.run(play(rules))
        yield {"solve rate": solved, "node accuracy": an.partial_by_key(keys, 3, episodes)}


def games(task, model, folder, *skills):
    import game_rollouts as gr
    import game_search as gs

    runner, data = gr.load(task)
    rollouts = gr.Rollouts(task, runner, data, folder, model)
    for text in ("", *skills):
        rows = rollouts.evaluate(text, "test", list(data["test"]))
        yield {metric: gs.by_task(rows, metric) for metric in gs.METRICS[task]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skill", required=True, type=Path, help="text or Markdown file with the skill")
    parser.add_argument("--family", required=True, choices=FAMILIES, help="luna is a paid API")
    parser.add_argument("--model", required=True, help="qwen: 4b, 9b, 27b. gemma: e2b, 12b, 31b. gpt: 20b, 120b. luna: luna")
    parser.add_argument("--task", required=True, choices=CALLS)
    parser.add_argument("--port", type=int, help="serving port, if not the default in scripts/model_registry.py")
    args = parser.parse_args()
    if args.model.lower() not in FAMILIES[args.family]:
        parser.error(f"--model for {args.family} must be one of {', '.join(FAMILIES[args.family])}")
    skill = args.skill.read_text().strip()
    if not skill:
        parser.error(f"{args.skill} is empty")

    from game_search import paired, save
    from model_registry import apply_effort, resolve

    model = resolve(FAMILIES[args.family][args.model.lower()], args.port)
    try:
        model.check()
    except Exception as exc:
        sys.exit(f"{model.name} is not available on port {model.port}: {exc}")
    apply_effort([model])

    folder = OUT / args.task
    folder.mkdir(parents=True, exist_ok=True)
    lock = (folder / f"{model.key}_{model.port}.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"A transfer test of {model.label} on {args.task} is already running")

    if args.task == "hiddenbench":
        arms = hiddenbench(model, folder, skill)
    elif args.task in ("calbench", "hanabi"):
        arms = games(args.task, model, folder, skill)
    else:
        arms = agentsnet(args.task, model, folder, skill)
    print(f"{model.label} on {args.task}, no skill (saved episodes are reused)", flush=True)
    baseline = next(arms)
    print(f"{model.label} on {args.task}, with {args.skill}", flush=True)
    tested = next(arms)

    def line(label, scores, base):
        r = paired(scores, base)
        return f"  {label:<10}{r['gain']:>8.3f} ± {(r['ci'][1] - r['ci'][0]) / 2:.3f}"

    metrics = {}
    print(f"\n{model.label} on {args.task}, {len(next(iter(tested.values())))} test instances x 3 repeats, "
          "± 95% interval over instances")
    for name, scores in tested.items():
        metrics[name] = dict(per_task=dict(baseline=baseline[name], skill=scores), **paired(scores, baseline[name]))
        zero = dict.fromkeys(scores, 0)
        print(name, line("no skill", baseline[name], zero), line("skill", scores, zero),
              line("change", scores, baseline[name]), sep="\n")
    digest = hashlib.sha256(skill.encode()).hexdigest()[:8]
    path = folder / f"{model.key}_{model.port}" / f"{args.skill.stem}_{digest}.json"
    save(path, dict(task=args.task, model=model.name, port=model.port, skill=skill, metrics=metrics))
    print(f"\nSaved to {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
