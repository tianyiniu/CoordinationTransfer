"""Trace2Skill (Ni et al., EMNLP 2026) for one model and task. Run through trace2skill.sh.

1. Collect one fixed pool of games without a skill (our search split x 2).
2. One analyst per game proposes additions to the skill, without seeing other games. Analysts of failed games look for
   the cause, analysts of successful games for what worked (the paper's +Combined setting).
3. Merge all proposals hierarchically into one document, favoring what several analysts found.
4. Repeat steps 2 and 3 for three independent seeds. Select on one dev repeat per instance.
5. Play held-out test games with and without the winner. Report an explicit no-skill fallback if no candidate survives.
The team's own model does every step. Never uses Luna. Prompts are adapted from github.com/Qwen-Applications/Trace2Skill (Apache 2.0).

Differences from the paper. The skill starts empty, so the no-skill games are games with the starting skill. The document
is a single file, because agents cannot open reference files. Failure analysts use one call with a trajectory
summary and the outcome. The selection partition is separate from both the trajectory pool and the test set.
"""

import argparse
import asyncio
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, median

from openai import OpenAIError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "scripts/hiddenbench")]
import transfer  # noqa: E402  sets the request environment, so it comes first
import baselines as bl  # noqa: E402
import q9_reflector  # noqa: E402
from game_search import bounded_trace, paired, read, save  # noqa: E402
from model_registry import apply_effort, resolve  # noqa: E402

MERGE_BATCH = 32  # proposals per merge call, as in the paper
MAX_EDITS = 3  # additions per analyst
MIN_WORDS = 5  # words per addition, as for our own rules
EDIT_WORDS = 100  # words per addition by an analyst
SKILL_WORDS = 1000  # whole document, the most our own skills can have (10 rules x 100 words)
ATTEMPTS = 5
WORKERS = 8
SEEDS = (0, 1, 2)

# What the analysts are told about each task. Same content as the SkillOpt settings in skillopt_coord/coord_adapter.py.
AGENTSNET = (
    "AgentsNet {task}. The skill is appended to the system prompt of every {label} agent on a graph of agents. Agents can "
    "only message neighbors, synchronously, with five deliveries before answering. Success requires the entire graph to be "
    "solved. Task: {objective} The record lists the messages each agent received, in order. A final answer that could not be "
    "parsed is shown as None and fails the game. Describe general coordination behavior. Do not change the output format, "
    "encode an instance-specific solution or name specific agents or graphs."
)
SETTING = dict(
    hiddenbench="HiddenBench group decision. The skill is appended to the system prompt of every member of a group of 3 or 4 "
    "{label} agents. The group must choose one option. Everyone sees the same shared facts, and each agent also holds one "
    "private fact that only it can see. Each agent sees its facts as one shuffled list and is not told which of them is "
    "private. The agents talk for 15 rounds (one or two sentences per turn, each agent sees the others' latest messages), then "
    "each votes. The score is the share of agents whose final vote is correct. Describe general discussion behavior that "
    "applies to any such group decision. Never mention scenario-specific names, places, options or facts.",
    matching=AGENTSNET.replace("{task}", "matching").replace(
        "{objective}", "each agent names a neighbor who names it back, or answers 'None'. No edge may have two 'None' endpoints."
    ),
    coloring=AGENTSNET.replace("{task}", "coloring").replace(
        "{objective}", "each agent chooses one group from Group 1 through Group K, where K is the maximum degree plus one. "
        "Adjacent agents must choose different groups."
    ),
    vertex_cover=AGENTSNET.replace("{task}", "vertex cover").replace(
        "{objective}", "each agent answers 'Yes' to be a coordinator or 'No' otherwise. Every edge needs at least one 'Yes' "
        "endpoint. Every 'Yes' agent must have at least one 'No' neighbor."
    ),
    calbench="CalBench. Five {label} agents each control a private 16-slot calendar and share the skill. Five meetings arrive "
    "one at a time. Three participants must independently schedule each meeting in the same slot. Agents have up to 15 turns of "
    "direct and group chat before submitting actions. Blocked slots cannot move. Moving earlier meetings requires agreement "
    "across all participants. Costs and labels are private. The primary goal is to schedule all five meetings, the second to "
    "keep rescheduling costs low. Keep the tools and output format. Never encode specific agents, meetings or slots.",
    hanabi="Hanabi. Three {label} players share the skill. Each sees the others' hands and Sherlock's deductions about its own "
    "cards, never the actual faces of its own cards. No chat is allowed. Only legal hints, plays and discards convey "
    "information. Each turn uses the current observation without a separate conversation history. The goal is the highest "
    "fireworks score out of 25. Losing all three lives gives zero. The record lists player IDs, hint targets, card indices and "
    "outcomes. Propose conventions for all seats that use only observable information. Keep the numbered move format. Never "
    "encode a deal.",
)

FAILURE = """You are an expert failure-analysis agent for teams of LLM agents. From the record of one game that did not fully succeed, diagnose why the team failed and propose additions to its skill.

Workflow
1. Identify where the result went wrong.
2. Trace it to the decision or message of an agent that caused it. Ground every claim in the record. Do not guess.
3. Check the cause. Would a different behavior, using only what that agent knew at that moment, have led to a better result? If not, revise the cause and check again.
Set "explained" to false if no cause passes this check. The game is then left out.

Put the causes in "causes", one or two sentences each. They must be systematic reasons, not symptoms.
Put at most three general lessons that would prevent similar failures in "lessons"."""
SUCCESS = """You are an expert in the analysis of teams of LLM agents. From the record of one successful game, identify what made it succeed and propose additions to the team's skill.

Workflow
1. Trace the messages and decisions that directly led to the result. Leave out wrong turns that were later corrected.
2. Identify the behaviors that were critical to the success. Ground every claim in the record.

Set "explained" to true, or to false if the success looks like luck. The game is then left out.
Put the critical behaviors in "causes", one or two sentences each.
Put at most three general lessons that would help in similar games in "lessons"."""
ANALYST = """{role}

Setting
{setting}

The skill is a document that every agent of the team gets. It is currently empty.

Record of the game
{record}

You see more than the agents did, such as private information and the outcome. Each addition must be executable by an individual agent with only what it knows when it acts. Never refer to the correct answer or to this record.

Turn the lessons into at most {edits} additions in "edits". Each has a short "section" heading and a "text" of at most {words} words. Write instructions, not observations. Be specific: say what to do and when. Leave out one-off details and advice that any capable model already follows."""
MERGE = """You are a skill edit coordinator. You receive independently proposed patches for the skill of a team of LLM agents. Each comes from one game, either a failure or a success, or from an earlier merge. Merge them into one coherent patch that prevents failures without losing proven behavior.

Setting
{setting}

Guidelines
1. Deduplicate. When patches propose the same or very similar additions, keep one, with the most specific and best wording.
2. Resolve conflicts. When additions contradict each other, choose the better supported one or combine both into a better one.
3. Preserve unique insights that are useful in general. Leave out what holds only for a single game.
4. Stay concise. The result must be no longer than the unique additions together and at most {words} words in total.
5. Keep additions independent, so that each can be applied without the others.
6. Prefer prevalent patterns. An addition that recurs across patches is evidence of a systematic property of the task. State it as a general principle and place it first.

The skill is currently empty. Its readers are the individual agents, who know only what they see during the game.

Patches
{patches}

Return the merged additions in "edits". Give each its "section" heading, its "text" and its "support", the number of games behind it (add up the support of the additions you combined)."""


def schema(edit, **extra):
    edits = {"type": "array", "items": record(section={"type": "string"}, text={"type": "string"}, **edit)}
    return record(**extra, edits=edits)


def record(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


STRINGS = {"type": "array", "items": {"type": "string"}}
ANALYSIS = schema({}, explained={"type": "boolean"}, causes=STRINGS, lessons=STRINGS)
MERGED = schema({"support": {"type": "integer"}}, reasoning={"type": "string"})
MERGED["properties"]["edits"]["minItems"] = 1  # the 9B often thought the merge through and then returned an empty list


def pool(task, model, folder):
    """The no-skill games on the search split, as dicts with id, success and the record that an analyst reads."""
    if task == "hiddenbench":
        import hb
        import hb_pipeline as hp

        hb.RUNS = folder / "runs"
        keys = hp.keys(hp.splits()["search"], hp.SEARCH_REPS)
        games = hb.run_batch(model.key, "hidden", hp.ROUNDS, "", keys, model=model)
        return [dict(id=f"{i}_r{r}", success=games[i, r]["acc"] == 1, record=hp.summarize(games[i, r], full_context=True))
                for i, r in keys]
    if task in bl.AGENTSNET:
        import agentsnet_iterative as an

        exp = an.Experiment(task, int(os.getenv("AN_WORKERS", "16")), agent=model, folder=folder, stable_io=True)
        graphs = exp.keys("search")
        keys = [(k, r) for k in graphs for r in range(2)]

        async def play():
            asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(exp.workers * 8 + 8))
            return await exp.evaluate([], graphs, 2)

        _, games = asyncio.run(play())
        return [dict(id=f"{k}_r{r}", success=bool(an.solved(d)), record=an.summarize(d, include_events=True))
                for (k, r), d in zip(keys, games)]
    import game_rollouts as gr

    runner, data = gr.load(task)
    rows = gr.Rollouts(task, runner, data, folder, model).evaluate("", "search", list(data["search"]))
    # No Hanabi game reaches 25, so the games above the pool's median count as its successes.
    middle = median(row["score_hle"] for row in rows) if task == "hanabi" else None
    return [dict(id=f"{row['task']}_r{row['rep']}", record=bounded_trace(row["summary"]),
                 success=row["score_hle"] > middle if task == "hanabi" else bool(row["all_five"])) for row in rows]


def specific(task, text):
    """Names an agent or an option of the benchmark, which our own search also rejects."""
    if task == "hiddenbench":
        import hb_pipeline

        return bool(hb_pipeline.answers_in(text))
    if task in bl.AGENTSNET:
        import agentsnet_iterative as an

        return bool(an.names_in(text))
    return False


def usable(task, edits, words):
    """Additions with cleaned text, without empty, overlong or instance-specific ones."""
    kept = []
    for edit in edits:
        section, text = edit["section"].strip(" #\n") or "General", " ".join(edit["text"].split()).lstrip("-* ")
        if MIN_WORDS <= len(text.split()) <= words and not specific(task, f"{section} {text}"):
            kept.append(dict(edit, section=section, text=text))
    return kept


class ServerDown(Exception):
    """The model server is unreachable. Not a RuntimeError, so that it is never taken for a model failure."""


def require_server(model):
    """Stop the task if the server is gone, so that an outage is not recorded as a model failure."""
    try:
        with q9_reflector.client(model):
            pass
    except (OpenAIError, RuntimeError) as exc:
        raise ServerDown(f"{model.name} is not available at {model.url}. Rerun to resume. {exc}") from exc


def settings(task, model, *more):
    """Digest of everything that shapes a skill, so that saved work is reused only while it still applies."""
    parts = [task, model.name, SEEDS, SETTING[task], FAILURE, SUCCESS, ANALYST, MERGE, ANALYSIS, MERGED, MERGE_BATCH,
             MAX_EDITS, MIN_WORDS, EDIT_WORDS, SKILL_WORDS, *more]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def ask(client, model, path, prompt, output, clean, seed):
    """Cache valid replies (including explicit abstentions). Retry failed calls with fresh, reproducible draws."""
    config = [model.name, seed, prompt, output, q9_reflector.MAX_TOKENS]
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    previous = read(path) if path.exists() else {}
    offset = 0
    if previous.get("digest") == digest:
        if previous["result"] is not None:
            return previous["result"]
        offset = previous["attempts"]
    tries, result = [], None
    while result is None and len(tries) < ATTEMPTS:
        # Derive the request seed independently of thread scheduling and cache hits.
        draw = int(hashlib.sha256(f"{seed}/{path.name}/{offset + len(tries)}".encode()).hexdigest()[:8], 16)
        attempt = dict(seed=draw, error="")
        tries.append(attempt)
        try:
            reply = client.chat.completions.create(
                model=model.name, messages=[dict(role="user", content=prompt)], max_tokens=q9_reflector.MAX_TOKENS,
                seed=draw, extra_body={"chat_template_kwargs": {"enable_thinking": True}},
                response_format={"type": "json_schema", "json_schema": {"name": "patch", "schema": output}})
        except OpenAIError as exc:
            attempt["error"] = f"{type(exc).__name__}: {exc}"
            continue
        try:
            if not reply.choices:
                raise ValueError("no choices")
            choice = reply.choices[0]
            attempt.update(raw=choice.message.content, finish=choice.finish_reason,
                           reasoning=q9_reflector.reasoning(reply), usage=reply.usage.model_dump() if reply.usage else {})
            if choice.finish_reason != "stop":
                raise ValueError(f"unfinished reply ({choice.finish_reason})")
            result = clean(json.loads(choice.message.content))
        except (TypeError, KeyError, ValueError, AttributeError) as exc:
            attempt["error"] = f"{type(exc).__name__}: {exc}"
    if result is None:
        require_server(model)
    save(path, dict(digest=digest, seed=seed, prompt=prompt, attempts=offset + len(tries), tries=tries, result=result))
    if result is None:
        print(f"MODEL FAILURE seed={seed} {path.name} after {len(tries)} attempts: {tries[-1]['error']}", flush=True)
    return result


def analyze(task, model, client, folder, game, seed):
    prompt = ANALYST.format(role=SUCCESS if game["success"] else FAILURE, setting=SETTING[task].replace("{label}", model.label),
                            record=game["record"], edits=MAX_EDITS, words=EDIT_WORDS)

    def clean(reply):
        if type(reply["explained"]) is not bool or not isinstance(reply["edits"], list):
            raise ValueError("invalid analyst response")
        if not reply["explained"]:
            return []
        edits = usable(task, reply["edits"], EDIT_WORDS)[:MAX_EDITS]
        if not edits:
            raise ValueError("explained without a usable addition")
        return [dict(section=e["section"], text=e["text"], support=1) for e in edits]

    edits = ask(client, model, folder / "analysts" / f"{game['id']}.json", prompt, ANALYSIS, clean, seed)
    status = "failed" if edits is None else "abstained" if not edits else f"{len(edits)} additions"
    print(f"seed={seed} analyst {game['id']} {status}", flush=True)
    return dict(source="success" if game["success"] else "failure", games=1, edits=edits)


def batches(items, size):
    """The authors' chunk_list. A remainder below half a batch is spread over the full ones."""
    full = max(1, len(items) // size)
    groups, rest = [items[i * size:(i + 1) * size] for i in range(full)], items[full * size:]
    if len(rest) >= size / 2:
        return [*groups, rest]
    for i, item in enumerate(rest):
        groups[i % full].append(item)
    return groups


def merge(task, model, client, path, group, seed):
    if len(group) == 1:
        return group[0]
    games = sum(p["games"] for p in group)
    patches = "\n\n".join(
        f"=== Patch {i} ({p['source']}, {p['games']} game{'s' * (p['games'] > 1)})\n"
        + "\n".join(f"[{e['section']}] {e['text']} (support {e['support']})" for e in p["edits"])
        for i, p in enumerate(group, 1))
    prompt = MERGE.format(setting=SETTING[task].replace("{label}", model.label), words=SKILL_WORDS, patches=patches)

    def clean(reply):
        edits = usable(task, reply["edits"], SKILL_WORDS)
        if not edits:
            raise ValueError("no usable addition")
        if any(type(e["support"]) is not int for e in edits):
            raise ValueError("invalid support count")
        merged = [dict(section=e["section"], text=e["text"], support=min(max(e["support"], 1), games)) for e in edits]
        if not document(merged):
            raise ValueError("no additions fit the document budget")
        return merged

    edits = ask(client, model, path, prompt, MERGED, clean, seed)
    if edits is None:
        return None
    print(path.stem, len(group), "patches to", len(edits), "additions", flush=True)
    return dict(source="merged", games=games, edits=edits)


def document(edits):
    """Apply the merged patch to the empty skill, best supported additions first, within the word limit."""
    sections, words = {}, 0
    for edit in sorted(edits, key=lambda e: -e["support"]):
        new = 0 if edit["section"] in sections else len(edit["section"].split()) + 1
        size = new + len(edit["text"].split()) + 1
        if words + size <= SKILL_WORDS:
            words += size
            sections.setdefault(edit["section"], []).append(edit["text"])
    return "\n\n".join(f"## {name}\n" + "\n".join(f"- {text}" for text in texts) for name, texts in sections.items())


def generate(task, model, client, folder, games, seed):
    """One independent evolution over the fixed search pool."""
    with ThreadPoolExecutor(WORKERS) as workers:
        replies = list(workers.map(lambda g: analyze(task, model, client, folder, g, seed), games))
        patches = [p for p in replies if p["edits"]]
        counts = dict(seed=seed, patches=len(patches), abstentions=sum(p["edits"] == [] for p in replies),
                      analyst_failures=sum(p["edits"] is None for p in replies))
        if not patches:
            return dict(**counts, status="analyst_failure" if counts["analyst_failures"] else "abstained")
        level = 1
        while len(patches) > 1:
            groups = batches(patches, MERGE_BATCH)
            paths = [folder / f"merge_{level}_{i}.json" for i in range(len(groups))]
            patches = list(workers.map(lambda a: merge(task, model, client, *a, seed=seed), zip(paths, groups)))
            if any(p is None for p in patches):
                return dict(**counts, status="merge_failure")
            level += 1
    skill = document(patches[0]["edits"])
    if not skill.strip():
        return dict(**counts, status="empty_document")
    return dict(**counts, status="generated", skill=skill, words=len(skill.split()))


def dev_scores(task, model, folder, skill):
    """One rollout (rep 0) for each select instance, using the reported task metric."""
    if task == "hiddenbench":
        import hb
        import hb_pipeline as hp

        hb.RUNS = folder / "runs"
        ids = hp.splits()["select"]
        runs = hb.run_batch(model.key, "hidden", hp.ROUNDS, skill, hp.keys(ids, 1), model=model)
        return hp.per_task(runs)
    if task in bl.AGENTSNET:
        import agentsnet_iterative as an

        exp = an.Experiment(task, int(os.getenv("AN_WORKERS", "16")), agent=model, folder=folder, stable_io=True)

        async def play():
            asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(exp.workers * 8 + 8))
            solved, _ = await exp.evaluate(skill, exp.keys("select"), 1)
            return solved

        return asyncio.run(play())

    import game_rollouts as gr

    runner, data = gr.load(task)
    games = gr.Rollouts(task, runner, data, folder, model)
    rows = games.evaluate_keys(skill, "select", [(k, 0) for k in data["select"]])
    return {row["task"]: row[bl.SHOWN[task][0]] for row in rows}


def model_failure(exc):
    """Recognize API failures, including ones wrapped by the task runners. Propagate data and code errors."""
    if isinstance(exc, OpenAIError):
        return True
    message = str(exc)
    if "model call(s) failed" in message or message == "missing usage":
        return True
    return "episodes failed twice" in message and any(
        kind in message for kind in ("OpenAIError", "APIError", "APIConnectionError", "APITimeoutError",
                                    "InternalServerError", "RateLimitError", "BadRequestError", "invalid vote")
    )


def learn(task, model, folder):
    games = pool(task, model, folder)
    counts = dict(games=len(games), successes=sum(g["success"] for g in games))
    print(f"{len(games)} games, {counts['successes']} successes", flush=True)
    candidates = []
    with q9_reflector.client(model) as client:
        for seed in SEEDS:
            dest = folder / f"seed_{seed}"
            dest.mkdir(parents=True, exist_ok=True)
            # A written skill is final. Otherwise a rerun would redraw its failed analysts and could change it.
            digest, path = settings(task, model, seed, games), dest / "candidate.json"
            candidate = read(path) if path.exists() else {}
            if candidate.get("settings") == digest and candidate.get("skill"):
                candidate = {k: v for k, v in candidate.items() if k not in ("dev_scores", "dev_mean", "error")}
            else:
                candidate = dict(generate(task, model, client, dest, games, seed), settings=digest)
                save(path, candidate)
            skill = candidate.get("skill", "")
            (dest / "skill.md").write_text(skill)
            if skill:
                try:
                    scores = dev_scores(task, model, dest, skill)
                except (OpenAIError, RuntimeError) as exc:
                    if not model_failure(exc):
                        raise
                    require_server(model)
                    print(f"MODEL FAILURE seed={seed} during dev: {exc}", flush=True)
                    candidate.update(status="dev_failure", error=str(exc))
                else:
                    candidate.update(status="evaluated", dev_scores=scores, dev_mean=mean(scores.values()))
            candidates.append(candidate)
            save(path, candidate)
            print(f"seed={seed} {candidate['status']} patches={candidate['patches']} "
                  f"abstentions={candidate['abstentions']} analyst_failures={candidate['analyst_failures']} "
                  f"dev={candidate.get('dev_mean', 'n/a')}", flush=True)

    valid = [c for c in candidates if c["status"] == "evaluated"]
    if valid and any(c["dev_scores"].keys() != valid[0]["dev_scores"].keys() for c in valid):
        raise RuntimeError("Mismatched dev sets")
    winner = max(valid, key=lambda c: (c["dev_mean"], -c["seed"]), default=None)
    skill = winner["skill"] if winner else ""
    status = "selected" if winner else (
        "all_abstained" if all(c["status"] == "abstained" for c in candidates) else "model_failure"
    )
    counts.update(status=status, selected_seed=winner["seed"] if winner else None,
                  patches=winner["patches"] if winner else 0, valid_candidates=len(valid),
                  dev_metric=bl.SHOWN[task][0], dev_repeats=1)
    save(folder / "selection.json", dict(task=task, model=model.name, **counts, candidates=candidates))
    (folder / "skill.md").write_text(skill)
    if winner:
        print(f"Selected seed {winner['seed']} by dev {counts['dev_metric']}={winner['dev_mean']:.4f}", flush=True)
    else:
        print(f"NO-SKILL FALLBACK ({status}). No eligible candidate. See {folder / 'selection.json'}", flush=True)
    return skill, counts


def finished(task, model, folder):
    """The saved result if it is final: a tested skill, or analysts who all found nothing to add. Failures are retried."""
    path = folder / "test.json"
    saved = read(path) if path.exists() else {}
    final = saved.get("status") == "all_abstained" or saved.get("no_skill_fallback") is False
    return saved if final and saved.get("settings") == settings(task, model) else None


def test(task, model, folder):
    folder.mkdir(parents=True, exist_ok=True)
    if finished(task, model, folder):
        print(f"{model.label} {task} is already finished. Delete {folder / 'test.json'} to run it again.", flush=True)
        return
    try:
        skill, counts = learn(task, model, folder)
    except (OpenAIError, RuntimeError) as exc:
        if not model_failure(exc):
            raise
        require_server(model)
        print(f"MODEL FAILURE during discovery: {exc}", flush=True)
        skill = ""
        counts = dict(status="discovery_failure", error=str(exc), selected_seed=None, valid_candidates=0,
                      games=None, successes=None, patches=0)
    skills = (skill,) if skill else ()
    if task == "hiddenbench":
        runs = transfer.hiddenbench(model, folder, *skills)
    elif task in bl.AGENTSNET:
        runs = transfer.agentsnet(task, model, folder, *skills)
    else:
        runs = transfer.games(task, model, folder, *skills)
    # A failed control cannot supply a fallback. Never invent an accuracy or select on test performance.
    base = next(runs)
    try:
        scores = next(runs) if skill else None
    except (OpenAIError, RuntimeError) as exc:
        if not model_failure(exc):
            raise
        require_server(model)
        print(f"MODEL FAILURE during held-out evaluation: {exc}", flush=True)
        counts.update(status="test_failure", error=str(exc))
        scores = None
    fallback = scores is None
    if fallback:
        scores = base
    gains = None if fallback else {metric: paired(scores[metric], base[metric]) for metric in scores}
    save(folder / "test.json", dict(task=task, model=model.name, port=model.port, repeats=3, skill=skill, **counts,
                                    no_skill_fallback=fallback, settings=settings(task, model),
                                    arms=dict(none=dict(per_task=base),
                                              trace2skill=dict(text="" if fallback else skill, per_task=scores, vs_no_skill=gains))))
    note = f"NO-SKILL FALLBACK: {counts['status']}" if fallback else f"seed {counts['selected_seed']}"
    print(f"{model.label} {summary(task, base, scores)} ({note})")


def summary(task, base, scores):
    metric, unit = bl.SHOWN[task]
    return f"{metric}. No skill {bl.cell(base[metric], unit)}, Trace2Skill {bl.cell(scores[metric], unit)}"


def report(model, out):
    lines = [f"# Trace2Skill, {model.label}", "",
             "Test instances x 3 repeats. ± is half of the 95% bootstrap interval over instances.", "",
             "Selection uses one dev repeat per instance. Fallback rows show no-skill accuracy.", "",
             "| Task | No skill | Trace2Skill | Change | Pool (successes) | Words | Selection |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for task in bl.TASKS:
        metric, unit = bl.SHOWN[task]
        cells = ["not finished", "", "", "", "", ""]
        if (out / task / "test.json").exists():
            saved = read(out / task / "test.json")
            base, scores = (saved["arms"][arm]["per_task"][metric] for arm in ("none", "trace2skill"))
            if saved.get("no_skill_fallback", not saved["skill"]):
                change, selection = "—", "No-skill fallback (" + saved.get("status", "empty skill") + ")"
                scores = base
            else:
                change = bl.cell({k: scores[k] - base[k] for k in base}, unit)
                if not change.startswith("-"):
                    change = "+" + change
                selection = (f"Seed {saved['selected_seed']} ({saved['valid_candidates']}/{len(SEEDS)} eligible)"
                             if "selected_seed" in saved else "Single candidate")
            pool_size = f"{saved['games']} ({saved['successes']})" if saved["games"] is not None else "—"
            cells = [bl.cell(base, unit), bl.cell(scores, unit), change,
                     pool_size, str(len(saved["skill"].split())), selection]
        lines.append(f"| {task}, {metric}{' (%)' if unit == '%' else unit} | " + " | ".join(cells) + " |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["check", "test", "report"])
    parser.add_argument("task", choices=bl.TASKS, nargs="?")
    args = parser.parse_args()
    model = resolve(os.environ["COORD_DEFAULT"])
    if not model.local:
        parser.error("Trace2Skill runs on local models only")
    out = ROOT / os.environ["SEARCH_OUT"]
    if args.stage == "report":
        return report(model, out)
    if not args.task:
        parser.error("Name a task")
    apply_effort([model])
    if args.stage == "check":
        specific(args.task, "")  # imports the task's code and data
        if args.task in ("calbench", "hanabi"):
            import game_rollouts

            game_rollouts.load(args.task)
        print(f"{args.task} ready")
    else:
        test(args.task, model, out / args.task)


if __name__ == "__main__":
    main()
