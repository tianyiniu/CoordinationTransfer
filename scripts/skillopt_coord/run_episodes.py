"""Run one batch of SkillOPT episodes in its own process."""

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from model_registry import apply_effort, resolve

OUT = ROOT / os.environ["SKILLOPT_OUT"]


def hiddenbench(skill, keys, model):
    sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
    import hb
    import hb_pipeline as hp

    if hb.THINK:
        raise RuntimeError("Team agents must run with thinking off (HB_THINK=0), as in our 9B runs")
    hb.RUNS = OUT / "hiddenbench/runs"
    keys = [(int(i), int(r)) for i, r in keys]
    res = hb.run_batch(model.key, "hidden", hp.ROUNDS, skill, keys, model=model)
    return [
        dict(task=i, rep=r, hard=res[(i, r)]["acc"], soft=res[(i, r)]["acc"], summary=hp.summarize(res[(i, r)]))
        for i, r in keys
    ]


def agentsnet(bench, skill, keys, model):
    sys.path.insert(0, str(ROOT / "scripts"))
    import agentsnet_iterative as an
    from concurrent.futures import ThreadPoolExecutor

    exp = an.Experiment(
        bench, int(os.environ.get("AN_WORKERS", "16")), agent=model, folder=OUT / bench / "runs"
    )

    rules = skill if skill else []  # [] matches the stored no-skill episodes

    async def go():
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=exp.workers * 8 + 8))
        await exp.evaluate(rules, [], 1)  # sets the skill file and endpoint exactly as evaluate() does
        digest = an.hashlib.sha256(an.render(rules).encode()).hexdigest()[:16]
        folder = exp.folder / f"{model.key}_{model.port}" / digest
        eps = await asyncio.gather(*(exp.episode(model.key, folder, k, int(r), rules) for k, r in keys))
        return {(k, int(r)): d for (k, r), d in zip(keys, eps)}

    eps = asyncio.run(go())
    return [
        dict(
            task=k,
            rep=int(r),
            hard=int(an.solved(eps[(k, int(r))])),
            soft=float(eps[(k, int(r))]["score"]),
            summary=an.summarize(eps[(k, int(r))]),
        )
        for k, r in keys
    ]


def run_games(bench, skill, keys, model, out):
    from game_rollouts import Rollouts, load

    runner, data = load(bench)
    keys = [(str(seed), rep) for seed, rep in keys]
    (split,) = [s for s, rows in data.items() if all(k in rows for k, _ in keys)]
    games = Rollouts(bench, runner, data, out / bench, model)
    rows = games.evaluate_keys(skill, split, keys)
    for row in rows:
        row["task"] = int(row["task"])
        if bench == "calbench":
            row.update(hard=row["all_five"], soft=row["meeting_rate"])
        else:
            row.update(hard=row["score_hle"] / 25, soft=row["progress"] / 25)
    return rows


if __name__ == "__main__":
    bench, req, res = sys.argv[1:4]
    q = json.loads(Path(req).read_text())
    model = resolve(q.get("model", "q9"), q.get("port"))
    apply_effort([model])
    if model != resolve(model.key):
        OUT = OUT / f"port_{model.port}"
    if bench == "hiddenbench":
        rows = hiddenbench(q["skill"].strip(), q["keys"], model)
    elif bench in ("matching", "coloring", "vertex_cover"):
        rows = agentsnet(bench, q["skill"].strip(), q["keys"], model)
    elif bench in ("calbench", "hanabi"):
        rows = run_games(bench, q["skill"].strip(), q["keys"], model, OUT)
    else:
        raise ValueError(f"Unknown benchmark {bench}")
    Path(res).write_text(json.dumps(rows))
