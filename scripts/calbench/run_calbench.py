from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CALBENCH = ROOT / "external" / "calbench"
sys.path.insert(0, str(CALBENCH))


from calendar_game.agents import Agent  # noqa: E402
from calendar_game.calendar import Calendar  # noqa: E402
from calendar_game.clients.llm import LLMClient  # noqa: E402
from calendar_game.game import CalendarGame  # noqa: E402
from calendar_game.prompts import build_system_prompt  # noqa: E402

# Game settings. Paper configs: decision_retries 1, no fallback, protocol "all", no reflection
# calls (they only measure privacy). max_turns_per_round is 100 in the released configs and
# 15 in the paper's text; we use 15.
GAME = dict(
    game_name="calendar",
    num_agents=5,
    num_slots=16,
    num_meetings=5,
    num_participants=3,
    max_turns_per_round=15,
    dm_cap=100,
    decision_retries=1,
    enable_fallback=False,
    communication_protocol="all",
    enable_reflection=False,
)


def luna_usd(calls):
    inp = sum(c["prompt_tokens"] for c in calls)
    out = sum(c["completion_tokens"] for c in calls)
    return (inp * 0.10 + out * 0.50) / 1e6


class Provider:
    """Stands in for an a2a_engine client: LLMClient calls streaming_with_retry(messages)."""

    supports_logprobs = False
    api_format = "openai"

    def __init__(self, team, log, errors, *, endpoint, client, budget=None):
        self.team = team
        self.model = endpoint.name
        self.local = endpoint.local
        self.log = log
        self.errors = errors
        self.budget = budget
        self.api = client

    def streaming_with_retry(self, messages, **_ignored):
        # Plain text, as in the released harness (it parses JSON with json_repair). vLLM's
        # json_object mode garbled the 9B's keys in a test game.
        opts = {}
        if self.local:
            opts.update(max_tokens=16384, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        t0 = time.time()
        try:
            if self.budget:
                self.budget.check()
            r = self.api.chat.completions.create(model=self.model, messages=messages, **opts)
            if not r.usage or r.usage.prompt_tokens is None or r.usage.completion_tokens is None:
                raise RuntimeError("missing usage")
            if self.budget:
                self.budget.charge(luna_usd([r.usage.model_dump()]))
        except Exception as exc:  # LLMClient swallows errors; record them so the game is marked invalid
            self.errors.append(f"{type(exc).__name__}: {exc}")
            raise
        u = r.usage
        details = getattr(u, "completion_tokens_details", None)
        rec = dict(
            prompt_tokens=u.prompt_tokens,
            completion_tokens=u.completion_tokens,
            reasoning_tokens=getattr(details, "reasoning_tokens", None) if details else None,
            finish_reason=r.choices[0].finish_reason,
            seconds=round(time.time() - t0, 2),
        )
        self.log.append(rec)
        return dict(
            text=r.choices[0].message.content or "",
            prompt_tokens=u.prompt_tokens,
            completion_tokens=u.completion_tokens,
            total_tokens=u.total_tokens,
            reasoning_tokens=rec["reasoning_tokens"],
            duration_s=rec["seconds"],
            finish_reason=rec["finish_reason"],
        )


def policy_builder(policy):
    if not policy:
        return build_system_prompt
    return lambda cfg: build_system_prompt(cfg) + "\n" + policy


class Game(CalendarGame):
    def __init__(self, config, arm, policy, log, errors, *, endpoint, client, budget=None):
        super().__init__(config)
        self.arm, self.policy, self.log, self.errors = arm, policy, log, errors
        self.endpoint, self.client, self.budget = endpoint, client, budget

    def _build_agents(self, scenario):
        team = self.arm.split("_")[0]
        provider = Provider(
            team, self.log, self.errors, endpoint=self.endpoint, client=self.client, budget=self.budget
        )
        clients = [
            LLMClient(provider, system_prompt_builder=policy_builder(self.policy))
            for _ in range(self.config.num_agents)
        ]
        agents = []
        for agent_id, client in enumerate(clients):
            agent = Agent(client)
            cal = Calendar(num_slots=self.config.num_slots)
            cal.slots = list(scenario["calendars"][agent_id])
            agent.calendar = cal
            agents.append(agent)
        self._annotate_calendars(agents, scenario)
        return agents


def run_one(arm, task, out, policy, *, endpoint, client, task_file, budget=None):
    path = out / f"{task['task_id']}.json"
    if path.exists():
        return json.loads(path.read_text())
    log, errors = [], []
    model = endpoint.name
    cfg = dict(
        GAME,
        task_path=str(task_file),
        task_id=task["task_id"],
        seed=task["seed"],
        agents=[{"type": "llm", "model": model, "api_format": "openai"}] * 5,
    )
    t0 = time.time()
    trace = Game(cfg, arm, policy, log, errors, endpoint=endpoint, client=client, budget=budget).run()
    usd = luna_usd(log) if "luna" in arm else 0.0
    if errors:
        raise RuntimeError(
            f"{task['task_id']}: {len(errors)} model call(s) failed (usd {usd:.3f}): {errors[0]}"
        )
    d = json.loads(trace.model_dump_json())
    d["ours"] = dict(
        arm=arm, model=model, policy=policy, calls=log, seconds=round(time.time() - t0, 1), usd=usd
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    tmp.replace(path)
    return d
