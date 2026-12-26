"""Team episodes for the coordination search. Load only the active game's dependencies."""

import asyncio
import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

from openai import AsyncOpenAI, OpenAI

from model_registry import ROOT
import game_traces as traces

SIZES = {"calbench": [18, 18, 45], "hanabi": [20, 15, 30]}
REPEATS = {"search": 2, "select": 4, "test": 3}


def load(task):
    """String seed keys survive JSON checkpoint round trips. CalBench names repeat across splits."""
    if task == "calbench":
        from calbench import run_calbench as runner

        calendars = traces.calendar_tasks()
        data = {
            s: {str(seed): row for seed, row in calendars[alias].items()}
            for s, alias in zip(REPEATS, ("train", "val", "test"))
        }
        for rows in data.values():
            for row in rows.values():
                if any(len(c) != 16 for c in row["calendars"]) or any(
                    len(set(m["participants"])) != 3 for m in row["meetings"]
                ):
                    raise ValueError("Expected 16 calendar slots and three participants per meeting")
    elif task == "hanabi":
        from hanabi import run_hanabi as runner

        runner.SCAFFOLD = traces.HANABI["scaffold"]
        runner.Q9_MAX_TOKENS = traces.HANABI["q9_max_tokens"]
        runner.Q9_THINK = traces.HANABI["q9_think"]
        raw = json.loads((ROOT / "data/hanabi.json").read_text())
        if any(type(seed) is not int for s in REPEATS for seed in raw[s]):
            raise ValueError("Expected integer deal seeds")
        data = {s: {str(seed): seed for seed in raw[s]} for s in REPEATS}
        if any(len(data[s]) != len(raw[s]) for s in REPEATS):
            raise ValueError("Duplicate deal seed")
        runner.make_env(traces.HANABI["players"], raw["search"][0]).reset()
    else:
        raise ValueError(task)
    if [len(data[s]) for s in REPEATS] != SIZES[task] or len(set().union(*data.values())) != sum(SIZES[task]):
        raise ValueError(f"Incorrect or overlapping {task} splits")
    return runner, data


def gated(metrics):
    """CalBench score of one game. Share of meetings scheduled if any meeting fails. 1 + CalBench's cost score
    (1 at the oracle's cost, 0 at the greedy scheduler's, clipped to 0-1) if all five are scheduled, so a full
    schedule always beats a partial one and cost separates full schedules."""
    scheduled = metrics["meetings_scheduled"]
    if scheduled < 5:
        return scheduled / 5
    cost = metrics["cost_score"]
    if not isinstance(cost, (int, float)) or not 0 <= cost <= 1:
        raise ValueError(f"Unexpected CalBench cost score {cost!r}")
    return 1 + cost


class Budget:
    """Log Luna calls even if a game is interrupted. In-flight calls may overshoot."""

    def __init__(self, folder):
        self.path = folder / "luna_usd.jsonl"
        self.lock = threading.Lock()
        self.spent = sum(map(float, self.path.read_text().splitlines())) if self.path.exists() else 0
        self.cap = float(os.getenv("GAME_LUNA_USD_CAP", "30"))
        if not 0 < self.cap < float("inf"):
            raise ValueError("GAME_LUNA_USD_CAP must be positive and finite")

    def check(self):
        if self.spent >= self.cap:
            raise RuntimeError(f"Luna stopping threshold reached at {self.spent:.2f} USD in {self.path.parent}")

    def charge(self, usd):
        with self.lock:
            with self.path.open("a") as f:
                print(usd, file=f)
            self.spent += usd


class Rollouts:
    def __init__(self, task, runner, data, folder, model):
        self.task, self.runner, self.data = task, runner, data
        self.folder, self.model = folder, model
        self.budget = Budget(folder)
        self.workers = int(os.getenv(task.upper() + "_WORKERS", "32" if task == "calbench" else "48"))
        if self.workers < 1:
            raise ValueError("Worker count must be positive")
        if not model.local:
            self.workers = min(self.workers, 12)

    def evaluate(self, skill, split, seeds):
        if not seeds or len(set(seeds)) != len(seeds) or not set(seeds) <= self.data[split].keys():
            raise ValueError(f"Expected distinct seeds from {split}")
        keys = [(seed, r) for seed in seeds for r in range(REPEATS[split])]
        return self.evaluate_keys(skill, split, keys)

    def evaluate_keys(self, skill, split, keys):
        # SkillOPT shuffles individual repeats and may request a subset of a scenario's repeats.
        if (
            not keys
            or len(set(keys)) != len(keys)
            or any(seed not in self.data[split] or rep not in range(REPEATS[split]) for seed, rep in keys)
        ):
            raise ValueError(f"Invalid scenario/repeat pairs for {split}")
        digest = hashlib.sha256(skill.encode()).hexdigest()[:16]
        cache = self.folder / "runs" / f"{self.model.key}_{self.model.port}" / digest / split
        kwargs = dict(
            base_url=self.model.url,
            api_key=self.model.api_key(),
            timeout=1800 if self.model.local else 600,
            max_retries=5,
        )
        if self.task == "calbench":
            rows = self.calendar(keys, skill, split, cache, kwargs)
        else:
            rows = asyncio.run(self.hanabi(keys, skill, cache, kwargs))
        if [(r["task"], r["rep"]) for r in rows] != keys:
            raise RuntimeError("Incomplete or misordered episode batch")
        return rows

    def calendar(self, keys, skill, split, cache, kwargs):
        arm = self.model.key + "_team"
        path = ROOT / "data/calbench" / (split + ".jsonl")

        def play(key):
            seed, rep = key
            task = self.data[split][seed]
            game = self.runner.run_one(
                arm,
                task,
                cache / seed / f"r{rep}",
                skill,
                endpoint=self.model,
                client=client,
                task_file=path,
                budget=None if self.model.local else self.budget,
            )
            m, meta, cfg = game["metrics"], game["ours"], game["config"]
            if (
                meta["model"] != self.model.name
                or meta["arm"] != arm
                or meta["policy"] != skill
                or cfg["seed"] != int(seed)
                or cfg["task_path"] != str(path)
                or m["task_id"] != task["task_id"]
                or any(cfg[k] != v for k, v in self.runner.GAME.items())
                or game["stopped"]
                or m["num_meetings"] != 5
                or not meta["calls"]
                or sum(e["type"] == "resolution" for e in game["events"]) != 5
            ):
                raise ValueError(f"Incomplete or incompatible CalBench game for {key}")
            print(arm, split, seed, rep, m["meetings_scheduled"], "/ 5", flush=True)
            return dict(
                task=seed,
                rep=rep,
                gated=gated(m),
                all_five=int(m["meetings_scheduled"] == 5),
                meeting_rate=m["meetings_scheduled"] / 5,
                cost_score=m["cost_score"],
                excess_cost=m["scheduled_only_excess_cost"],
                summary=traces.calendar_trace(game),
            )

        with OpenAI(**kwargs) as client, ThreadPoolExecutor(self.workers) as pool:
            return list(pool.map(play, keys))

    async def hanabi(self, keys, skill, cache, kwargs):
        h, model = self.runner, self.model
        players = traces.HANABI["players"]
        sem = asyncio.Semaphore(self.workers)

        async def play(seed, rep):
            folder = cache / f"r{rep}"
            folder.mkdir(parents=True, exist_ok=True)
            g = await h.play_game(
                client,
                model.key,
                model.key,
                False,
                int(seed),
                players,
                skill,
                self.budget,
                folder,
                sem,
                endpoint=model,
            )
            expected = dict(
                model=model.name,
                arm=model.key,
                seed=int(seed),
                players=players,
                skill=skill,
                open_hands=False,
                scaffold="sherlock",
                q9_think=False if model.local else None,
                q9_max_tokens=4096 if model.local else None,
            )
            if (
                any(g.get(k) != v for k, v in expected.items())
                or g["truncated"]
                or not g["turns"]
                or len(g["log"]) != g["turns"]
                or g["score_progress"] != sum(g["fireworks"].values())
                or g["lost_on_lives"] != (g["lives_left"] == 0)
                or g["score_hle"] != (0 if g["lost_on_lives"] else g["score_progress"])
            ):
                raise ValueError(f"Incomplete or incompatible Hanabi game for {seed}, repeat {rep}")
            return dict(
                task=seed,
                rep=rep,
                score_hle=g["score_hle"],
                progress=g["score_progress"],
                lost_on_lives=int(g["lost_on_lives"]),
                fallbacks=sum(t["fallback"] for t in g["log"]),
                summary=traces.hanabi_trace(g),
            )

        async with AsyncOpenAI(**kwargs) as client:
            return await asyncio.gather(*(play(*key) for key in keys))
