"""Test final skills from final_skills/ on another model, against no skill, on the held-out test set.

python3 transfer_exps.py --target q9                                    # all planned sources, methods and tasks
python3 transfer_exps.py --target q9 --source g12 --method GeCos --task hb an-c
python3 transfer_exps.py --target q9 --list                             # show which skills are ready, without playing

Skills are read only from final_skills/{model_id}/{method}/{model_id}_{method}_{task}.md, and every agent gets the text
exactly as written. Skills that are not in the library yet are listed and skipped. Without --source, the sources are the
other models of the target's family and of its weight class. Rerun the same command to resume.

Tasks run one after another. To run several at once, start one command per task.
"""

import argparse
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from statistics import mean, stdev

import transfer  # sets the request environment, so it comes before the task code

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT / "final_skills"
OUT = ROOT / "outputs/transfer_exps"
METHODS = ("GeCos", "SkillOPT", "Trace2Skill", "GEPA")
TASKS = {
    "hb": "hiddenbench",
    "an-c": "coloring",
    "an-m": "matching",
    "an-v": "vertex_cover",
    "cb": "calbench",
    "hi": "hanabi",
}
FAMILIES = (("q4", "q9", "q27"), ("oss20", "oss120"), ("g2", "g12", "g31"))
CLASSES = (("g2", "q4"), ("q9", "g12", "oss20"), ("q27", "g31", "oss120"))
MODELS = ("q4", "q9", "q27", "g2", "g12", "g31", "oss20", "oss120")
# Main metric of each task and the factor that turns it into a percentage.
SHOWN = {"hiddenbench": ("vote accuracy", 100), "calbench": ("all_five", 100), "hanabi": ("score_hle", 4)}
# Concurrency for HiddenBench, graphs per AgentsNet task, CalBench and Hanabi, as in baselines.sh.
WORKERS = dict(
    q27=(16, 2, 8, 16), g31=(16, 4, 8, 16), q4=(24, 8, 16, 24), g12=(32, 4, 16, 32), oss20=(32, 8, 16, 24),
    oss120=(32, 8, 16, 24), q9=(32, 8, 32, 48), g2=(32, 8, 32, 48),
)  # fmt: skip


def skill_path(model, method, task):
    return LIBRARY / model / method / f"{model}_{method}_{task}.md"


def planned_sources(target):
    return [m for m in MODELS if m != target and any(m in g and target in g for g in FAMILIES + CLASSES)]


def result_spec(model, code, skill, bundle_id):
    """Keep the result path stable across resumes, but identify the bundle that actually wrote it."""
    name = skill_path(skill["source"], skill["method"], code).stem
    digest = hashlib.sha256(skill["text"].encode()).hexdigest()
    path = OUT / model.key / f"{name}_{model.port}_{digest[:16]}.json"
    task = TASKS[code]
    return path, dict(
        target=model.key, model=model.name, port=model.port, task=task, repeats=3,
        metric=SHOWN.get(task, ("solve rate", 100))[0], **skill, skill_sha256=digest, bundle_id=bundle_id,
    )


def load(sources, methods, task):
    """The skills in the library for one task, and the names of those that are not there yet."""
    skills, missing = {}, []
    for source in sources:
        for method in methods:
            path = skill_path(source, method, task)
            text = path.read_text().strip() if path.exists() else ""
            if text:
                skills[path.stem] = dict(source=source, method=method, text=text)
            else:
                missing.append(path.stem)
    return skills, missing


def reuse_no_skill(model, task, folder):
    """Copy no-skill test games that baselines.sh or trace2skill.sh already played with this model."""
    copied = 0
    empty = hashlib.sha256(b"").hexdigest()[:16]
    for method in ("baselines", "trace2skill"):
        old = ROOT / "outputs" / method / model.key / task
        for path in [*old.rglob("none/*.json"), *old.rglob(f"{empty}/**/*.json")]:
            new = folder / path.relative_to(old)
            if new.exists():
                continue
            try:
                json.loads(path.read_text())
            except ValueError:
                continue  # still being written
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, f"{new}.tmp")
            os.replace(f"{new}.tmp", new)
            copied += 1
    if copied:
        print(f"Copied {copied} no-skill games from earlier runs of {model.key}", flush=True)


def summary(scores, scale):
    xs = [scale * x for x in scores.values()]
    return mean(xs), stdev(xs) / len(xs) ** 0.5


def play(target, port, code, skills):
    from game_search import paired, save
    from model_registry import apply_effort, resolve

    task = TASKS[code]
    model = resolve(target, port)
    try:
        model.check()
    except Exception as exc:
        sys.exit(f"{model.name} is not available on port {model.port}: {exc}")
    apply_effort([model])

    # Same folder and lock as transfer.py, so both share their saved games.
    folder = transfer.OUT / task
    folder.mkdir(parents=True, exist_ok=True)
    lock = (folder / f"{model.key}_{model.port}.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"A transfer test of {model.label} on {task} is already running")
    reuse_no_skill(model, task, folder)

    texts = [s["text"] for s in skills.values()]
    if task == "hiddenbench":
        arms = transfer.hiddenbench(model, folder, *texts)
    elif task in ("calbench", "hanabi"):
        arms = transfer.games(task, model, folder, *texts)
    else:
        arms = transfer.agentsnet(task, model, folder, *texts)
    print(f"=== {model.label} on {task}, no skill (saved games are reused)", flush=True)
    baseline = next(arms)
    metric, scale = SHOWN.get(task, ("solve rate", 100))
    lines = [f"no skill {summary(baseline[metric], scale)[0]:.1f} ± {summary(baseline[metric], scale)[1]:.1f}"]
    for name, skill in skills.items():
        print(f"=== {model.label} on {task}, {name}", flush=True)
        tested = next(arms)
        metrics = {
            m: dict(per_task=dict(baseline=baseline[m], skill=scores), **paired(scores, baseline[m]))
            for m, scores in tested.items()
        }
        change = {k: tested[metric][k] - baseline[metric][k] for k in baseline[metric]}
        (score, sem), (gain, gain_sem) = summary(tested[metric], scale), summary(change, scale)
        path, metadata = result_spec(model, code, skill, os.getenv("CT_TRANSFER_BUNDLE_ID"))
        result = dict(
            **metadata,
            percent=dict(score=score, sem=sem, change=gain, change_sem=gain_sem), metrics=metrics,
        )
        save(path, result)
        lines.append(f"{name} {score:.1f} ± {sem:.1f}, change {gain:+.1f} ± {gain_sem:.1f}")
    print(f"\n{model.label} on {task}, {metric} in percent ± SEM over {len(baseline[metric])} test instances x 3 repeats")
    print("\n".join(f"  {line}" for line in lines))
    print(f"Saved to {(OUT / target).relative_to(ROOT)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", required=True, choices=MODELS, help="model that receives the skills")
    parser.add_argument("--source", nargs="+", choices=MODELS, help="models that learned the skills")
    parser.add_argument("--method", nargs="+", choices=METHODS, default=METHODS, help="default: all methods")
    parser.add_argument("--task", nargs="+", choices=TASKS, default=list(TASKS), help="default: all six")
    parser.add_argument("--port", type=int, help="serving port, if not the default in scripts/model_registry.py")
    parser.add_argument("--list", action="store_true", help="only show which skills are ready")
    args = parser.parse_args()
    sources = args.source or planned_sources(args.target)

    ready = {task: load(sources, args.method, task) for task in args.task}
    for task, (skills, missing) in ready.items():
        print(f"{task}: {len(skills)} ready ({', '.join(skills) or 'none'})")
        if missing:
            print(f"  not in final_skills/ yet, skipped: {', '.join(missing)}")
    if args.list:
        return
    tasks = [task for task, (skills, _) in ready.items() if skills]
    if not tasks:
        sys.exit("No skills to test")
    for var, n in zip(("HB_MAX_WORKERS", "AN_WORKERS", "CALBENCH_WORKERS", "HANABI_WORKERS"), WORKERS[args.target]):
        os.environ.setdefault(var, str(n))
    if len(tasks) == 1:
        play(args.target, args.port, tasks[0], ready[tasks[0]][0])
        return
    # Each task gets its own process, because the task modules keep global state.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so that kill also stops the task being played
    failed = []
    for task in tasks:
        command = [sys.executable, "-u", __file__, "--target", args.target, "--source", *sources]
        command += ["--method", *args.method, "--task", task]
        if args.port:
            command += ["--port", str(args.port)]
        with subprocess.Popen(command) as process:
            try:
                process.wait()
            finally:
                process.terminate()  # no effect after a normal exit
        if process.returncode:
            failed.append(task)
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}. Rerun the same command to resume.")


if __name__ == "__main__":
    main()
