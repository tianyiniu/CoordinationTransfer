import json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model_registry import ROOT

sys.path.insert(0, str(ROOT / "external/hiddenbench"))
import hiddenbench.simulator as sim  # noqa: E402
from hiddenbench.benchmark import load_json_benchmark  # noqa: E402
from hiddenbench.models import extract_json_object  # noqa: E402
from openai import OpenAI  # noqa: E402


class Client:
    """chat / chat_json as HiddenBench expects; logs usage (never content of the key)."""

    def __init__(self, kind, log, model):
        self.kind, self.log = kind, log
        self.endpoint = model
        self.model_name = self.endpoint.name
        self.c = OpenAI(
            base_url=self.endpoint.url,
            api_key=self.endpoint.api_key(),
            timeout=900 if self.endpoint.local else 600,
        )

    def _call(self, messages, json_mode, schema=None):
        kw = {"model": self.model_name, "messages": messages}
        if json_mode and self.endpoint.local:
            # vLLM json_object mode after thinking returned '{}'; constrain to the official vote schema instead
            kw["response_format"] = {"type": "json_schema", "json_schema": {"name": "vote", "schema": schema}}
        elif json_mode:
            kw["response_format"] = {"type": "json_object"}
        if self.endpoint.local:
            kw["max_tokens"] = 16384
            kw["extra_body"] = {"chat_template_kwargs": {"enable_thinking": THINK}}
        err = None
        for attempt in range(5):
            try:
                t = time.time()
                r = self.c.chat.completions.create(**kw)
                u = r.usage.model_dump() if r.usage else {}
                self.log(
                    {
                        "model": self.kind,
                        "json": json_mode,
                        "sec": round(time.time() - t, 1),
                        "usage": u,
                        "finish": r.choices[0].finish_reason,
                    }
                )
                return r.choices[0].message.content or ""
            except Exception as e:  # retried, then raised
                err = e
                time.sleep(min(2**attempt, 30))
        raise err

    def chat(self, messages):
        return self._call(messages, False)

    def chat_json(self, messages, schema):
        extra = {
            "role": "user",
            "content": "Return only one valid JSON object. Do not include markdown or commentary.",
        }
        return extract_json_object(self._call(messages + [extra], True, schema))


# 2026-12-15: thinking off by default; with it on, Qwen spent ~5k tokens (60-80 s) per one-sentence turn,
# so a 15-round episode (68 sequential calls) took over an hour.
THINK = os.environ.get("HB_THINK", "0") == "1"
ORIG = sim.instantiate_agents
LOCAL = threading.local()


def patched(task, model_client, profile, prompts, rng, **kw):
    agents, assign = ORIG(task, model_client, profile, prompts, rng, **kw)
    cfg = LOCAL.cfg
    for i, a in enumerate(agents):
        a.model_client = cfg["clients"][i]
        if cfg["skill"]:
            a.history[0]["content"] += "\n\n" + cfg["skill"]
        assign[i]["model"] = cfg["clients"][i].kind
    return agents, assign


sim.instantiate_agents = patched


import hashlib

BENCH = {t.id: t for t in load_json_benchmark(ROOT / "data/benchmark.json")}
RUNS = ROOT / "outputs/hiddenbench/runs"


def skill_dir(team, profile, rounds, skill):
    h = hashlib.sha256(skill.strip().encode()).hexdigest()[:12] if skill.strip() else "none"
    return RUNS / f"{team}_{profile}_r{rounds}" / h


def episode(team, profile, rounds, skill, i, r, out, model):
    task = BENCH[i]
    n = len(task.hidden_information)
    lock = threading.Lock()
    logf = out / "calls" / f"{i}_r{r}.jsonl"
    if logf.exists():
        logf.unlink()

    def log(rec):
        with lock, open(logf, "a") as f:
            f.write(json.dumps(rec) + "\n")

    LOCAL.cfg = {"clients": [Client(team, log, model) for _ in range(n)], "skill": skill}
    run = sim.run_scenario(task, LOCAL.cfg["clients"][0], profile, rounds=rounds, seed=2026 + i * 10_000 + r)
    votes = [v["vote"] for v in run["final_votes"]]
    run.update(
        {
            "team": team,
            "rep": r,
            "skill": skill,
            "think": THINK,
            "acc": sum(v == task.correct_answer for v in votes) / len(votes),
            "acc_initial": sum(v["vote"] == task.correct_answer for v in run["initial_votes"]) / n,
            "majority_ok": sum(v == task.correct_answer for v in votes) * 2 > len(votes),
        }
    )
    path = out / f"{i}_r{r}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(run, indent=1))
    tmp.replace(path)
    return run


def run_batch(team, profile, rounds, skill, keys, model, workers=48):
    """Run (task, rep) keys not yet on disk; return {key: run}. Failed episodes are retried once, then raised."""
    if model.key != team:
        raise ValueError("Team and model disagree")
    workers = min(workers, int(os.environ.get("HB_MAX_WORKERS", workers)))
    if workers < 1:
        raise ValueError("HB_MAX_WORKERS must be positive")
    skill = skill.strip()
    out = skill_dir(f"{team}_{model.port}", profile, rounds, skill)
    (out / "calls").mkdir(parents=True, exist_ok=True)
    (out / "skill.txt").write_text(skill)

    def episode_file(i, r):
        path = out / f"{i}_r{r}.json"
        return path

    todo = [k for k in keys if not episode_file(*k).exists()]
    for attempt in range(2):
        failed = []
        with ThreadPoolExecutor(min(workers, max(1, len(todo)))) as ex:
            fs = {
                ex.submit(episode, team, profile, rounds, skill, i, r, out, model): (i, r)
                for i, r in todo
            }
            for f in as_completed(fs):
                try:
                    f.result()
                except Exception as e:
                    failed.append((fs[f], f"{type(e).__name__}: {str(e)[:200]}"))
        if not failed:
            break
        print(f"{len(failed)} episodes failed (attempt {attempt}): {failed[:2]}", flush=True)
        todo = [k for k, _ in failed]
    if failed:
        raise RuntimeError(f"{len(failed)} episodes failed twice in {out}: {failed[:3]}")
    res = {}
    for i, r in keys:
        d = json.loads(episode_file(i, r).read_text())
        if d.get("model") != model.name:
            raise ValueError(f"Cached model disagrees with {model.name}")
        if d["task_id"] != i or d["rep"] != r or d["think"] != THINK:
            raise ValueError("Cached control settings do not match")
        if d["skill"] != skill or d["team"] != team or d["profile"] != profile or len(d["rounds"]) != rounds:
            raise ValueError(f"cached episode does not match request: {out}/{i}_r{r}.json")
        res[(i, r)] = d
    return res


def cost():
    """Luna dollars over all call logs under RUNS ($0.10/M input, $0.01/M cached, $0.50/M output)."""
    p = c = o = 0
    for f in RUNS.glob("*/*/calls/*.jsonl"):
        for line in f.read_text().splitlines():
            x = json.loads(line)
            if x["model"] != "luna":
                continue
            u = x["usage"]
            p += u.get("prompt_tokens") or 0
            o += u.get("completion_tokens") or 0
            c += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    return (p - c) * 0.10e-6 + c * 0.01e-6 + o * 0.50e-6
