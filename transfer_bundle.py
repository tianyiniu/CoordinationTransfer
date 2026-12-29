"""Run every transfer cell of one target model and one method through transfer_exps.py.

python3 transfer_bundle.py --target q9 --method GeCos
python3 transfer_bundle.py --target q9 --method GeCos --exclude "(q4, hb)" "(g12, cb)"
python3 transfer_bundle.py --target q9 --method GeCos --list            # only print the cells

A cell is one skill given to the target: (source model, task) --> (target model, task). The sources are the other models
of the target's family and of its weight class. --exclude leaves out the cells with that source model and task.

To keep the load steady, the cells of one task run one after another and share that task's concurrency limit, so more
sources make a run longer, not heavier. HiddenBench and the three AgentsNet tasks start together, CalBench starts when
HiddenBench ends, and Hanabi when two AgentsNet tasks have ended. Rerun the same command to resume. Ctrl+C stops all tasks.
Run one bundle at a time per target model.
"""

import argparse
import fcntl
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
from statistics import mean
from uuid import uuid4

from transfer_exps import METHODS, MODELS, OUT, ROOT, TASKS, load, planned_sources, result_spec

AGENTSNET = ("an-c", "an-m", "an-v")


def pair(text):
    """(q4, hb), q4,hb and q4:hb all mean the same cell."""
    parts = re.findall(r"[\w-]+", text)
    if len(parts) != 2 or parts[0] not in MODELS or parts[1] not in TASKS:
        raise argparse.ArgumentTypeError(
            f'{text!r} is not a pair like "(q4, hb)". Models: {", ".join(MODELS)}. Tasks: {", ".join(TASKS)}'
        )
    return tuple(parts)


def show(title, cells, target):
    print(f"\n{title} ({len(cells)})")
    for source, task in cells:
        print(f"  ({source}, {task}) --> ({target}, {task})")


def say(text):
    print(time.strftime("[%F %T] ") + text, flush=True)


def can_start(task, unfinished):
    if task == "cb":
        return "hb" not in unfinished
    if task == "hi":
        return sum(t in unfinished for t in AGENTSNET) <= 1
    return True


def stop(running):
    for process, _ in running.values():
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for process, _ in running.values():
        try:
            process.wait(10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)


def run(target, method, port, sources, bundle_id):
    """Play each task's cells in its own process and return the tasks that failed."""
    logs = OUT / target / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    waiting, running, failed = [t for t in ("hb", *AGENTSNET, "cb", "hi") if t in sources], {}, []
    try:
        while waiting or running:
            for task in [t for t in waiting if can_start(t, {*waiting, *running})]:
                command = [sys.executable, "-Bu", str(ROOT / "transfer_exps.py"), "--target", target]
                command += ["--method", method, "--task", task, "--source", *sources[task]]
                if port:
                    command += ["--port", str(port)]
                log = logs / f"{method}_{task}.log"
                with log.open("a") as out:
                    # A session of its own, so that stopping it also stops everything it started.
                    process = subprocess.Popen(
                        command, stdout=out, stderr=subprocess.STDOUT, start_new_session=True,
                        env={**os.environ, "CT_TRANSFER_BUNDLE_ID": bundle_id},
                    )
                running[task] = process, log
                waiting.remove(task)
                say(f"start {task} from {', '.join(sources[task])} (log: {log.relative_to(ROOT)})")
            time.sleep(1)
            for task, (process, log) in list(running.items()):
                if process.poll() is not None:
                    del running[task]
                    if process.returncode:
                        failed.append(task)
                    say(f"{'FAILED' if process.returncode else 'done'} {task}" + (f", see {log}" if process.returncode else ""))
    finally:
        stop(running)
    return failed


def read_change(path, expected):
    result = json.loads(path.read_text())
    if not isinstance(result, dict) or any(result.get(k) != v for k, v in expected.items()):
        raise ValueError("stale or mismatched result")
    scores = result["percent"]
    if not all(math.isfinite(scores[k]) for k in ("change", "change_sem")) or scores["change_sem"] < 0:
        raise ValueError("invalid change or SEM")
    return scores


def report(model, method, cells, bundle_id):
    """Include only cells written by this invocation, even if a worker failed partway through."""
    incomplete = set()
    print(f"\nChange from no skill on {model.key} with {method} skills, in percentage points ± SEM")
    for source in dict.fromkeys(s for s, _ in cells):
        done, parts = {}, []
        for task in TASKS:
            if (source, task) not in cells:
                continue
            path, expected = result_spec(model, task, cells[source, task], bundle_id)
            try:
                scores = read_change(path, expected)
            except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
                reason = "missing result" if isinstance(exc, FileNotFoundError) else str(exc)
                parts.append(f"{task} FAILED ({reason})")
                incomplete.add(task)
                continue
            done[task] = scores
            parts.append(f"{task} {scores['change']:+.1f} ± {scores['change_sem']:.1f}")
        text = ", ".join(parts)
        if len(done) == len(TASKS):
            sem = sum(r["change_sem"] ** 2 for r in done.values()) ** 0.5 / len(TASKS)
            text += f", average {mean(r['change'] for r in done.values()):+.1f} ± {sem:.1f}"
        else:
            text += f" ({len(done)} of {len(TASKS)} tasks, so no average)"
        print(f"  {source}: {text}")
    return incomplete


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", required=True, choices=MODELS, help="model that receives the skills")
    parser.add_argument("--method", required=True, choices=METHODS, help="method that learned the skills")
    parser.add_argument("--exclude", nargs="+", type=pair, default=[], metavar='"(MODEL, TASK)"', help="cells to leave out")
    parser.add_argument("--port", type=int, help="serving port, if not the default in scripts/model_registry.py")
    parser.add_argument("--list", action="store_true", help="only print the cells")
    args = parser.parse_args()

    planned = [(source, task) for task in TASKS for source in planned_sources(args.target)]
    unknown = [cell for cell in args.exclude if cell not in planned]
    if unknown:
        parser.error(f"not planned for {args.target}: {', '.join(f'({s}, {t})' for s, t in unknown)}")
    excluded = [cell for cell in planned if cell in args.exclude]
    # Snapshot the requested text before any staggered workers start.
    cells, missing = {}, []
    for source, task in planned:
        if (source, task) in excluded:
            continue
        skills, _ = load([source], [args.method], task)
        if skills:
            cells[source, task] = next(iter(skills.values()))
        else:
            missing.append((source, task))
    show("Cells to run", cells, args.target)
    show("Excluded cells", excluded, args.target)
    show("Cells that cannot run yet, because the skill is not in final_skills/", missing, args.target)
    print(flush=True)
    if args.list:
        return
    if not cells:
        sys.exit("No cells to run")

    from model_registry import resolve

    model = resolve(args.target, args.port)
    try:
        model.check()
    except Exception as exc:
        sys.exit(f"{model.name} is not available on port {model.port}: {exc}")
    (OUT / args.target).mkdir(parents=True, exist_ok=True)
    lock = (OUT / args.target / "bundle.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"Another bundle for {args.target} is already running")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that kill also stops the tasks

    sources = {}
    for source, task in cells:
        sources.setdefault(task, []).append(source)
    bundle_id = uuid4().hex
    try:
        failed = run(args.target, args.method, model.port, sources, bundle_id)
    except KeyboardInterrupt:
        sys.exit("\nStopped. Finished games are saved, so the same command resumes.")
    incomplete = report(model, args.method, cells, bundle_id)
    if failed or incomplete:
        tasks = ", ".join(t for t in TASKS if t in failed or t in incomplete)
        sys.exit(f"Failed tasks: {tasks}. Rerun the same command to resume.")


if __name__ == "__main__":
    main()
