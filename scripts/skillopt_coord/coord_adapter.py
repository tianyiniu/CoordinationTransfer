"""Coordination episodes for SkillOPT-Scaled. Preserve the baseline summaries and objectives."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/skillopt"))
from skillopt.datasets.base import BatchSpec, SplitDataLoader
from skillopt.envs.base import EnvAdapter
from skillopt.envs.task_output import confined_task_output_dir

sys.path.insert(0, str(ROOT / "scripts"))
from model_registry import MODELS, plan
from game_traces import CAL_FILES, calendar_tasks


# Half of the search episodes (instances x 2 repeats), so an epoch makes two updates.
BATCHES = dict(hiddenbench=20, matching=18, coloring=18, vertex_cover=18, calbench=18, hanabi=20)
# SkillOPT's end-of-epoch comparison holds up to 40 transcripts and is skipped silently if it overflows the context.
# Tokens of transcripts it may hold, leaving room for the skill, 20 task descriptions and an 8,000-token reply.
# Reserve about 20% of the served context for instructions and generation.
COMPARISON_TOKENS = {
    key: 105000 if model.context_length == 131072 else 160000
    for key, model in MODELS.items() if model.local
}


def comparison_chars(bench, reflector):
    # Measured on saved transcripts, 4-5 characters per token in discussions and 2.3-3.3 in game logs.
    return int(COMPARISON_TOKENS[reflector.key] * (2.5 if bench in ("calbench", "hanabi") else 3.6))


def scaled_options(bench):
    models = plan()
    agent, reflector = models["agent"], models["reflector"]
    for model in models.values():
        if model.key not in COMPARISON_TOKENS:
            raise ValueError(f"SkillOPT is set up for {', '.join(COMPARISON_TOKENS)}, not {model.key}")
    out = ROOT / os.environ["SKILLOPT_OUT"] / bench / "train"
    return [
        "--config",
        str(Path(__file__).with_name("scaled.yaml")),
        "--cfg-options",
        f"env.name=coord_{bench}",
        f"train.batch_size={BATCHES[bench]}",
        f"model.optimizer={reflector.name}",
        f"model.target={agent.name}",
        f"model.qwen_chat_base_url={reflector.url}",
        f"model.optimizer_qwen_chat_base_url={reflector.url}",
        f"model.target_qwen_chat_base_url={agent.url}",
        f"env.out_root={out}",
        f"optimizer.longitudinal_traj_char_budget={comparison_chars(bench, reflector)}",
    ]


REPS = {"train": 2, "val": 4, "test": 3}

HB_SETTING = (
    "HiddenBench group decision. The skill document is appended to the system prompt of every member of a group "
    "of 3 or 4 Qwen3.5-9B agents. The group must choose one option. Everyone sees the same shared facts, and each "
    "agent also holds one private fact that only it can see. Each agent sees its facts as one shuffled list and is "
    "not told which of them is private. The agents talk for 15 rounds (one or two sentences per "
    "turn, each agent sees the others' latest messages), then each votes. The score is the share of agents whose "
    "final vote is correct. The skill must describe general discussion behaviour that applies to any such group "
    "decision: never mention scenario-specific names, places, options or facts."
)
AN_SETTING = (
    "AgentsNet {task}. The skill document is appended to the system prompt of every Qwen3.5-9B agent on a graph "
    "of agents. Agents can only message neighbors, synchronously, with five deliveries before answering. Success "
    "requires the entire graph to be solved. Task: {objective} Each transcript lists incoming messages per agent "
    "in order. A missing parse is shown as None{unmatched}. A missing parse fails the "
    "episode. The skill must describe general coordination behaviour: do not change the output format, do not "
    "encode an instance-specific solution, and never name specific agents or graphs."
)
AN_OBJECTIVES = {
    "matching": "each agent names a neighbor who names it back, or answers 'None'. No edge may have two 'None' endpoints.",
    "coloring": "each agent chooses one group from Group 1 through Group K, where K is the maximum degree plus one. "
    "Adjacent agents must choose different groups.",
    "vertex_cover": "each agent answers 'Yes' to be a coordinator or 'No' otherwise. Every edge needs at least "
    "one 'Yes' endpoint. Every 'Yes' agent must have at least one 'No' neighbor.",
}

BENCH = {
    "hiddenbench": dict(setting=HB_SETTING, splits="data/hiddenbench.json"),
    "calbench": dict(
        splits=CAL_FILES,
        setting="CalBench. Five Qwen3.5-9B agents each control a private 16-slot calendar. "
        "Five meetings arrive one at a time. Three participants must independently schedule each "
        "meeting in the same slot. Agents have up to 15 turns of direct and group chat before "
        "submitting actions. Blocked slots cannot move. Moving earlier meetings requires agreement "
        "across all participants. Keep costs and labels private. The primary goal is to schedule "
        "all five meetings. Minimize rescheduling costs. Write general coordination rules for all "
        "agents. Preserve the tools and output format. Never encode specific agents, meetings or slots.",
    ),
    "hanabi": dict(
        splits="data/hanabi.json",
        setting="Hanabi. Three Qwen3.5-9B players share the skill. Each sees others' hands and "
        "Sherlock's deductions about their own cards, never the actual faces of their own cards. "
        "No chat is allowed. Only legal hints, plays and discards convey information. Each turn "
        "uses the current observation without a separate conversation history. Maximize the "
        "fireworks score out of 25. Losing all three lives gives zero. The trace lists player IDs, "
        "hint targets, card indices, and outcomes. Propose general conventions for all seats that "
        "use only observable information. Preserve the numbered move format. Never encode a deal.",
    ),
}
for task, objective in AN_OBJECTIVES.items():
    setting = AN_SETTING.format(
        task=task.replace("_", " "),
        objective=objective,
        unmatched=", while the literal unmatched answer is 'None'" if task == "matching" else "",
    )
    BENCH[task] = dict(setting=setting, splits="data/graphs.json")


def split_ids(bench: str) -> dict[str, list]:
    if bench == "calbench":
        # Task names repeat across files. Scenario seeds are globally unique.
        return {split: list(rows) for split, rows in calendar_tasks().items()}
    if bench in ("hiddenbench", "hanabi"):
        s = json.loads((ROOT / BENCH[bench]["splits"]).read_text())
        return {"train": s["search"], "val": s["select"], "test": s["test"]}
    keys = list(json.loads((ROOT / BENCH[bench]["splits"]).read_text()))
    return {
        "train": [k for k in keys if k.startswith("search_")],
        "val": [k for k in keys if k.startswith("select_")],
        "test": [k for k in keys if k.startswith("test_")],
    }


def items_for(bench: str, split: str) -> list[dict]:
    out = []
    ids = split_ids(bench)[split]
    for t in ids:
        for r in range(REPS[split]):
            ttype = str(t).split("_")[1] if bench in AN_OBJECTIVES else bench
            out.append({"id": f"{t}_r{r}", "task": t, "rep": r, "task_type": ttype})
    return out


def run_episodes(bench: str, skill: str, items: list[dict], work: Path, *, final=False) -> list[dict]:
    tasks = {it["task"] for it in items}
    (split,) = [s for s, ids in split_ids(bench).items() if tasks and tasks.issubset(ids)]
    if final and split != "test":
        raise ValueError("Final transfer requires test items")
    role = "final" if final else dict(train="agent", val="selection", test="transfer")[split]
    model = plan(include_final=final)[role]
    work.mkdir(parents=True, exist_ok=True)
    req, res = work / "episodes_request.json", work / "episodes_result.json"
    req.write_text(
        json.dumps(
            {
                "skill": skill,
                "model": model.key,
                "port": model.port,
                "keys": [[it["task"], it["rep"]] for it in items],
            }
        )
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("VIRTUAL_ENV", "PYTHON"))}
    log = work / "episodes.log"
    with log.open("a") as f:
        p = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "scripts/skillopt_coord/run_episodes.py"),
                bench,
                str(req),
                str(res),
            ],
            cwd=ROOT,
            env=env,
            stdout=f,
            stderr=subprocess.STDOUT,
        )
    if p.returncode:
        raise RuntimeError(f"episode runner failed ({p.returncode}); see {log}")
    rows = json.loads(res.read_text())
    expected = [(str(it["task"]), it["rep"]) for it in items]
    actual = [(str(row["task"]), row["rep"]) for row in rows]
    if actual != expected:
        raise RuntimeError(f"Incomplete or misordered {bench} episode results in {res}")
    return rows


class CoordDataLoader(SplitDataLoader):
    def __init__(self, bench: str, **kw):
        self.bench = bench
        super().__init__(split_dir="unused", split_mode="split_dir", **kw)

    def setup(self, cfg: dict) -> None:
        self._splits = {s: items_for(self.bench, s) for s in ("train", "val", "test")}
        print(f"  [CoordDataLoader:{self.bench}] " + " ".join(f"{k}={len(v)}" for k, v in self._splits.items()))

    def load_split_items(self, split_path: str) -> list[dict]:
        raise NotImplementedError


class CoordAdapter(EnvAdapter):
    bench = ""

    def __init__(
        self,
        analyst_workers: int = 16,
        failure_only: bool = False,
        minibatch_size: int = 8,
        edit_budget: int = 4,
        seed: int = 42,
    ) -> None:
        self.analyst_workers = analyst_workers
        self.failure_only = failure_only
        self.minibatch_size = minibatch_size
        self.edit_budget = edit_budget
        self.dataloader = CoordDataLoader(self.bench, seed=seed)
        self.recorded = set()

    def setup(self, cfg: dict) -> None:
        super().setup(cfg)
        self.dataloader.setup(cfg)

    def get_dataloader(self):
        return self.dataloader

    def build_env_from_batch(self, batch: BatchSpec, **kwargs):
        return list(batch.payload or [])

    def build_train_env(self, batch_size: int, seed: int, **kwargs):
        return self.build_env_from_batch(
            self.dataloader.build_train_batch(batch_size=batch_size, seed=seed, **kwargs)
        )

    def build_eval_env(self, env_num: int, split: str, seed: int, **kwargs):
        return self.build_env_from_batch(
            self.dataloader.build_eval_batch(env_num=env_num, split=split, seed=seed, **kwargs)
        )

    def record_stage(self, stage, model, message):
        if stage not in self.recorded:
            subprocess.run(
                [
                    "bash",
                    str(ROOT / "scripts/history.sh"),
                    f"SkillOpt {self.bench} {stage} done",
                    f"{model.label}. {message}",
                ]
            )
            self.recorded.add(stage)

    def rollout(self, env_manager, skill_content: str, out_dir: str, **kwargs) -> list[dict]:
        items = list(env_manager)
        setting = BENCH[self.bench]["setting"]
        models = plan()
        setting = setting.replace("Qwen3.5-9B", models["agent"].label)
        # The trainer skips the final gate when the last skill is already the winner.
        name = Path(out_dir).name
        if name in ("final_selection_eval", "test_eval_baseline"):
            self.record_stage("discovery", models["agent"], "All eight updates complete.")
        if name == "test_eval_baseline":
            self.record_stage("selection", models["selection"], "Starting held-out evaluation.")
        rows = run_episodes(self.bench, skill_content, items, Path(out_dir))
        results = []
        for it, row in zip(items, rows):
            d = confined_task_output_dir(out_dir, it["id"], map_unsafe=True)
            os.makedirs(d, exist_ok=True)
            Path(d, "conversation.json").write_text(
                json.dumps([{"role": "episode", "content": row["summary"]}])
            )
            if self.bench == "hiddenbench":
                why = f"share of agents with a correct final vote = {row['hard']:.2f}"
            elif self.bench == "calbench":
                why = f"scheduled {round(5 * row['soft'])}/5 meetings"
            elif self.bench == "hanabi":
                why = f"HLE score {round(25 * row['hard'])}/25, progress {round(25 * row['soft'])}/25"
            else:
                why = f"solved={bool(row['hard'])}, partial score={row['soft']:.2f}"
            results.append(
                {
                    "id": it["id"],
                    "hard": row["hard"],
                    "soft": row["soft"],
                    "task_type": it["task_type"],
                    "task_description": setting,
                    "fail_reason": why,
                    "n_turns": 1,
                }
            )
        Path(out_dir, "rollouts.json").write_text(json.dumps(results, indent=1))
        return results

    def get_task_types(self) -> list[str]:
        seen = []
        for it in self.dataloader.train_items + self.dataloader.val_items + self.dataloader.test_items:
            if it["task_type"] not in seen:
                seen.append(it["task_type"])
        return seen


class HiddenBenchAdapter(CoordAdapter):
    bench = "hiddenbench"


class MatchingAdapter(CoordAdapter):
    bench = "matching"


class ColoringAdapter(CoordAdapter):
    bench = "coloring"


class VertexCoverAdapter(CoordAdapter):
    bench = "vertex_cover"


class CalBenchAdapter(CoordAdapter):
    bench = "calbench"


class HanabiAdapter(CoordAdapter):
    bench = "hanabi"


ADAPTERS = {
    f"coord_{cls.bench}": cls
    for cls in (
        HiddenBenchAdapter,
        MatchingAdapter,
        ColoringAdapter,
        VertexCoverAdapter,
        CalBenchAdapter,
        HanabiAdapter,
    )
}
