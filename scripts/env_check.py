"""Shared code of the env_tests/ scripts. Each run checks one served model."""

import argparse
import asyncio
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/env_tests"
FAMILIES = {
    "qwen": {"4b": "q4", "9b": "q9", "27b": "q27"},
    "gemma": {"e2b": "g2", "12b": "g12", "31b": "g31"},
    "gpt": {"20b": "oss20", "120b": "oss120"},
}
# Model calls per episode. Exact for HiddenBench, exact without format retries for AgentsNet, and typical for the
# two games, whose length varies. Only the progress bars and ETA use them.
CALLS = dict(hiddenbench=51, matching=48, coloring=48, vertex_cover=48, calbench=75, hanabi=10)
HANABI_TURNS = 5  # a full game takes about 60 turns, one after another
MAX_UNUSABLE = 0.25  # a task fails if more than this share of its replies cannot be used, even after retries
RULE = "Share the information that only you have before the group settles on a decision."


def setup(family, description, with_tasks=False):
    """Parse the flags, switch to the project environment and check that the model is being served."""
    sizes = FAMILIES[family]
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--model",
        required=True,
        choices=sizes,
        type=lambda s: s.lower() if s.lower().endswith("b") else s.lower() + "b",
        help="which model of the family to check",
    )
    parser.add_argument("--port", type=int, help="serving port, if not the default in scripts/model_registry.py")
    if with_tasks:
        parser.add_argument("--tasks", nargs="+", choices=CALLS, default=list(CALLS), help="default: all six")
    args = parser.parse_args()

    env = ROOT / ".venv"
    if Path(sys.prefix).resolve() != env.resolve():
        python = str(env / "bin/python")
        if not os.path.exists(python):
            sys.exit("The project environment is missing. Run first: bash setup.sh")
        os.execv(python, [python, "-B", *sys.argv])

    from model_registry import resolve

    model = resolve(sizes[args.model], args.port)
    try:
        model.check()
    except Exception as exc:
        sys.exit(
            f"FAIL: {model.name} is not available on port {model.port} ({exc}).\n"
            f"Deploy it first and wait until it is ready: bash deploy.sh {model.key} GPU_IDS"
        )
    print(f"{model.name} is served on port {model.port}.\n", flush=True)
    return model, args


# ---------------------------------------------------------------- one short call with and without reasoning


def simple(family):
    model, _ = setup(family, "Make one short call with and one without reasoning, and check that both replies parse.")
    from openai import OpenAI

    from model_registry import EFFORT
    from q9_reflector import reasoning

    # Test the first reply. The production GPT-OSS wrapper can issue a follow-up.
    effort = EFFORT.get(model.name)
    if effort:
        print("GPT-OSS cannot turn reasoning off. The experiments use low effort instead, and so does this check.\n")
    schema = {
        "type": "object",
        "properties": {"answer": {"type": "integer"}},
        "required": ["answer"],
        "additionalProperties": False,
    }
    passed = True
    with OpenAI(base_url=model.url, api_key="local", timeout=600, max_retries=0) as client:
        for think in (False, True):
            if effort:
                level = effort["reflector" if think else "agent"]
                title = f"Reasoning effort {level}"
                options = {"reasoning_effort": level}
            else:
                title = "With reasoning" if think else "Without reasoning"
                options = {"extra_body": {"chat_template_kwargs": {"enable_thinking": think}}}
            began = time.time()
            try:
                reply = client.chat.completions.create(
                    model=model.name,
                    messages=[
                        dict(
                            role="user",
                            content="How many prime numbers are there between 10 and 30? "
                            'Return only a JSON object such as {"answer": 3}.',
                        )
                    ],
                    max_tokens=16384,
                    response_format={"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
                    **options,
                )
                if not reply.choices:
                    raise ValueError("No choices returned")
                text, thought = reply.choices[0].message.content or "", reasoning(reply)
            except Exception as exc:
                print(f"{title}\n  FAIL  the request failed: {type(exc).__name__}: {exc}\n")
                passed = False
                continue
            try:
                obj = json.loads(text)
                valid = isinstance(obj, dict) and obj.keys() == {"answer"} and type(obj["answer"]) is int
            except (ValueError, TypeError):
                valid = False
            checks = [
                (f"the reply finished normally (finish_reason={reply.choices[0].finish_reason})",
                 reply.choices[0].finish_reason == "stop"),
                (f"the answer parses as JSON: {text[:80]!r}", valid),
            ]
            if think:
                checks.append((f"reasoning is returned separately ({len(thought)} characters)", bool(thought.strip())))
            elif not effort:
                checks.append((f"no reasoning is returned ({len(thought)} characters)", not thought.strip()))
            tokens = reply.usage.completion_tokens if reply.usage else "unknown"
            print(f"{title}, {tokens} tokens in {time.time() - began:.1f}s")
            for label, ok in checks:
                print(f"  {'ok  ' if ok else 'FAIL'}  {label}")
                passed &= ok
            print()
    print(f"RESULT: {'PASS' if passed else 'FAIL'}. {model.label} replies "
          f"{'parse correctly in both modes.' if passed else 'did not pass every check above.'}")
    sys.exit(0 if passed else 1)


# ---------------------------------------------------------------- one episode of each task


def count_calls(notify):
    """Report every finished model call of this process, whichever client the benchmark uses."""
    from openai.resources.chat.completions import AsyncCompletions, Completions

    create, acreate = Completions.create, AsyncCompletions.create

    @functools.wraps(create)
    def counted(self, *args, **kw):
        result = create(self, *args, **kw)
        notify("call")
        return result

    @functools.wraps(acreate)
    async def acounted(self, *args, **kw):
        result = await acreate(self, *args, **kw)
        notify("call")
        return result

    Completions.create, AsyncCompletions.create = counted, acounted


def stop_early(runner, turns):
    """Make Hanabi games end after a number of turns. Only this process is affected."""
    make_env = runner.make_env

    def short_env(*args):
        env = make_env(*args)
        step, taken = env.step, []

        def counted(move):
            obs, reward, done, info = step(move)
            taken.append(move)
            return obs, reward, done or len(taken) >= turns, info

        env.step = counted
        return env

    runner.make_env = short_env


def usable_calendar_reply(text, actions):
    """CalBench returns [] for both an intentional empty action list and a parse failure."""
    stripped = re.sub(r"```(?:json)?\s*\n?(.*?)\n?\s*```", r"\1", text, flags=re.DOTALL).strip()
    try:
        obj = json.loads(stripped)
    except ValueError:
        # Keep the runner's recovered actions, but never infer a valid empty list from broken JSON.
        return bool(actions)
    raw = obj.get("actions") if isinstance(obj, dict) else obj
    return isinstance(raw, list) and all(isinstance(item, dict) for item in raw) and raw == actions


def play(task, model, folder):
    """Play one episode with the pipeline's own runner. Returns a score line, unusable replies and all replies."""
    if task == "hiddenbench":
        sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
        import hb
        import hb_pipeline as hp

        hb.RUNS, key = folder, (6, 0)  # a search scenario with three agents
        d = hb.run_batch(model.key, "hidden", hp.ROUNDS, hp.render([RULE]), [key], model)[key]
        said = [m["response"] for m in d["discussion_transcript"]]
        return f"{d['acc']:.0%} of final votes correct", sum(not s.strip() for s in said), len(said)

    if task in ("matching", "coloring", "vertex_cover"):
        import agentsnet_iterative as an

        exp = an.Experiment(task, 1, agent=model, folder=folder, stable_io=True)
        _, (d,) = asyncio.run(exp.evaluate([RULE], ["search_ws_0"], 1))
        nodes, answers = d["graph"]["nodes"], d["answers"]
        # The literal string "None" is a valid unmatched choice. Python None means parsing failed.
        valid = sum(answer is not None for answer in answers)
        if len(answers) != len(nodes) or valid != len(nodes):
            raise ValueError(f"{valid} of {len(nodes)} final answers parsed after retries")
        events = [
            e
            for node, answer in zip(nodes, answers)
            for e in an.generation_events(d["transcripts"][node["name"]], answer, an.protocol.parse_messages)
        ]
        lost = sum(e.endswith("no messages sent") for e in events)
        return f"task score {d['score']:.2f}", lost, len(nodes) * an.ROUNDS

    from game_rollouts import Rollouts, load

    runner, data = load(task)
    parsed = []
    if task == "calbench":
        from calendar_game.clients import llm

        parse = llm._parse_response

        def watched(text):
            result = parse(text)
            parsed.append(usable_calendar_reply(text, result[0]))
            return result

        llm._parse_response = watched
    else:
        stop_early(runner, HANABI_TURNS)
    seed = next(iter(data["search"]))
    skill = "COORDINATION RULES\n1. " + RULE
    (row,) = Rollouts(task, runner, data, folder, model).evaluate_keys(skill, "search", [(seed, 0)])
    if task == "calbench":
        return f"{round(5 * row['meeting_rate'])} of 5 meetings scheduled", parsed.count(False), len(parsed)
    turns = json.loads(next(folder.rglob(f"*_s{seed}.json")).read_text())["turns"]
    return f"{row['progress']} cards played in {turns} turns, stopped early on purpose", row["fallbacks"], turns


def worker(task, key, port):
    # stdout carries progress to the parent. Everything the benchmark prints goes to the log (stderr).
    signals = os.fdopen(os.dup(1), "w", buffering=1)
    os.dup2(2, 1)
    lock = threading.Lock()

    def notify(line):
        with lock:
            print(line, file=signals)

    os.environ["HB_THINK"] = "0"
    from model_registry import apply_effort, resolve

    model = resolve(key, port)
    apply_effort([model])
    count_calls(notify)
    score, unusable, replies = play(task, model, OUT / key / task)
    notify(json.dumps(dict(score=score, unusable=unusable, replies=replies)))


def span(seconds):
    m, s = divmod(int(seconds), 60)
    return f"{m // 60}h{m % 60:02d}m" if m >= 60 else f"{m}m{s:02d}s"


class Episode:
    def __init__(self, task, model):
        self.task, self.calls, self.result, self.end = task, 0, None, None
        folder = OUT / model.key / task
        shutil.rmtree(folder, ignore_errors=True)  # never reuse an earlier episode
        folder.mkdir(parents=True)
        self.log = folder / "log.txt"
        self.began = time.time()
        with self.log.open("w") as log:
            self.process = subprocess.Popen(
                [sys.executable, "-Bu", __file__, task, model.key, str(model.port)],
                stdout=subprocess.PIPE, stderr=log, text=True, cwd=ROOT,
            )
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        for line in self.process.stdout:
            if line.strip() == "call":
                self.calls += 1
            else:
                self.result = json.loads(line)
        self.process.wait()
        self.end = time.time()

    @property
    def error(self):
        """Why the task failed, or an empty string."""
        if self.process.returncode != 0 or not self.result:
            lines = [s for s in self.log.read_text().splitlines() if s.strip()]
            return lines[-1][:300] if lines else f"exit code {self.process.returncode}"
        r = self.result
        if not r["replies"]:
            return "no replies were checked"
        if r["unusable"] > MAX_UNUSABLE * r["replies"]:
            return f"{r['unusable']} of {r['replies']} replies could not be used"
        return ""

    def left(self):
        """Estimated seconds left, or None before there is enough to go on."""
        if self.end:
            return 0
        if self.calls < 3:
            return None
        return (time.time() - self.began) / self.calls * max(CALLS[self.task] - self.calls, 1)

    def line(self):
        share = 1 if self.end else min(self.calls / CALLS[self.task], 0.99)
        if self.end:
            state = "FAILED" if self.error else "done"
        elif self.left() is None:
            state = "estimating"
        elif self.calls >= CALLS[self.task]:
            state = "almost done"
        else:
            state = f"about {span(self.left())} left"
        bar = "#" * int(20 * share)
        elapsed = span((self.end or time.time()) - self.began)
        return f"{self.task:<13}[{bar:<20}] {share:>4.0%}  {self.calls:>3} calls  {elapsed:>7}  {state}"


def show(episodes, redraw):
    lefts = [e.left() for e in episodes]
    eta = "estimating" if None in lefts else f"about {span(max(lefts))}"
    done = sum(bool(e.end) for e in episodes)
    lines = [e.line() for e in episodes] + [f"{done} of {len(episodes)} episodes finished. Time left: {eta}"]
    width = shutil.get_terminal_size().columns - 1
    if redraw:
        print(f"\033[{len(lines)}A", end="")
    for line in lines:
        print(line[:width] + "\033[K" if sys.stdout.isatty() else line)
    sys.stdout.flush()


def tasks(family):
    model, args = setup(family, "Play one episode of each task and report whether every task runs.", with_tasks=True)
    chosen = [t for t in CALLS if t in args.tasks]
    print("Playing one episode of each task at the same time. CalBench and Hanabi vary in length, so their times are "
          "rough.")
    if "hanabi" in chosen:
        print(f"Hanabi stops after {HANABI_TURNS} turns.")
    print()
    episodes = [Episode(t, model) for t in chosen]
    tty, first = sys.stdout.isatty(), True
    try:
        while True:
            running = [e for e in episodes if not e.end]
            show(episodes, redraw=tty and not first)
            first = False
            if not running:
                break
            finished = len(episodes) - len(running)
            for _ in range(2 if tty else 60):  # without a terminal, print every 30 s or when a task ends
                time.sleep(0.5)
                if sum(bool(e.end) for e in episodes) != finished:
                    break
    except KeyboardInterrupt:
        for e in episodes:
            e.process.terminate()
        sys.exit("\nStopped before every task finished. No conclusion.")

    print()
    for e in episodes:
        if e.error:
            print(f"FAIL  {e.task:<13}{e.error}\n      log: {e.log.relative_to(ROOT)}")
        else:
            r = e.result
            note = f" ({r['unusable']} of {r['replies']} replies could not be used)" if r["unusable"] else ""
            print(f"PASS  {e.task:<13}{r['score']}{note}")
    failed = [e.task for e in episodes if e.error]
    skipped = [t for t in CALLS if t not in chosen]
    print("\nScores of single episodes say nothing about model quality.")
    if failed:
        print(f"RESULT: FAIL. {model.label} cannot run every task. Failed: {', '.join(failed)}.")
    elif skipped:
        print(f"RESULT: PASS for {', '.join(chosen)} with {model.label}. Not checked: {', '.join(skipped)}.")
    else:
        print(f"RESULT: PASS. All {len(chosen)} tasks are fully executable with {model.label}.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    worker(sys.argv[1], sys.argv[2], int(sys.argv[3]))
