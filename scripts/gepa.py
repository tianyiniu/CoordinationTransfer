"""GEPA (Agrawal et al., ICLR 2026) for one model and task. Run through gepa.sh.

The search is the authors' own engine (external/gepa, commit 787d1519) with its default settings, which are the paper's:
Pareto-based choice of the parent, minibatches of three, one reflection call per iteration with the authors' prompt, and
a child joins the pool only if it beats its parent on the minibatch. This file is the adapter that plays our games.

1. Score the empty skill on the validation set.
2. Pick a parent from the Pareto front, play it on three search instances, let the model rewrite the whole skill from the
   three games and their feedback, and play the new skill on the same instances.
3. If the total improved, play the new skill on the full validation set and add it to the pool. Repeat within the budget.
4. Return the pool's best skill on validation, which can be the empty one, and test it with and without the skill.

Feedback set = our search split, Pareto set = our selection split, both x 2 repeats. The score of an instance is the mean
over its repeats. Our own search repeats the selection split four times and plays about 550 games per task. Two repeats
let GEPA reach a similar number of iterations with BUDGET games.
The team's own model writes the skills. Merge is off, since it recombines prompts of different modules and we have one.
Our additions to the prompt are the description of the setting, the reminder of what an agent can know, and the closing
request for general behavior without instance-specific facts. The last one narrows the authors' prompt, which asks for
all niche and domain-specific facts.
"""

import argparse
import asyncio
import hashlib
from collections import Counter
from functools import lru_cache
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from openai import OpenAIError

ROOT = Path(__file__).resolve().parents[1]
# The authors' package comes first, because this file has the same name.
sys.path[:0] = [str(ROOT / p) for p in ("external/gepa", "", "scripts", "scripts/hiddenbench")]
import gepa  # noqa: E402
import transfer  # noqa: E402  sets the request environment, so it comes before the task code
import baselines as bl  # noqa: E402
import game_traces as traces  # noqa: E402
import q9_reflector  # noqa: E402
from game_search import METRICS, SEARCH, bounded_trace, by_task, paired, read, save  # noqa: E402
from gepa.core.adapter import EvaluationBatch  # noqa: E402
from gepa.lm import LMOutput  # noqa: E402
from gepa.strategies.instruction_proposal import InstructionProposalSignature, parse_proposal  # noqa: E402
from model_registry import EFFORT, apply_effort, resolve  # noqa: E402
from reflector_examples import worst_per_task  # noqa: E402
from trace2skill import SETTING, ServerDown, model_failure, require_server  # noqa: E402

BUDGET = 400  # Requested episodes including cache hits and padding. Finish the last iteration.
MINIBATCH = 3
REPEATS = dict(search=2, select=2)
SEED = 0
PERFECT = dict(calbench=2, hanabi=25)  # 1 for the other tasks
TEMPLATE = """{setting}

The assistant below is each agent of this team, and the instructions are the skill that all of them get. The skill starts out empty. You see more than an agent does, such as private information and the outcome. Every instruction must be executable by an individual agent with only what it knows when it acts.

""" + InstructionProposalSignature.default_prompt_template + """

Write general coordination behavior for unseen instances. Omit instance-specific facts, identifiers, answers and solutions. Each agent must be able to follow every instruction using only information available to that agent when it acts."""


class ModelFailure(Exception):
    """Retryable inference failure. Never enter an artificial batch score into the Pareto set."""


@lru_cache(maxsize=1)
def engine_digest():
    package = Path(gepa.__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(str(path.relative_to(package)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def settings(task, model):
    """Digest of the data, prompts and settings, plus the authors' engine. Saved work is kept only while it is the same.

    Our own code is left out, so that an edit to it does not discard a search. After a change that alters the games or
    the scores, delete the task's folder to start over.
    """
    if task == "hiddenbench":
        files = ["data/hiddenbench.json", "data/benchmark.json"]
    elif task in bl.AGENTSNET:
        files = ["data/graphs.json"]
    else:
        files = list(traces.CAL_FILES.values()) if task == "calbench" else ["data/hanabi.json"]
    parts = [task, model.name, model.port, EFFORT.get(model.name), SETTING[task], TEMPLATE, BUDGET,
             MINIBATCH, REPEATS, SEED, q9_reflector.MAX_TOKENS, engine_digest(), PERFECT.get(task, 1),
             SEARCH.get(task), METRICS.get(task), bl.SHOWN[task],
             {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def instances(task, split):
    if task == "hiddenbench":
        return read(ROOT / "data/hiddenbench.json")[split]
    if task in bl.AGENTSNET:
        import agentsnet_iterative as an

        return [k for k in an.graphs() if k.startswith(split + "_")]
    import game_rollouts as gr

    return list(gr.load(task)[1][split])


def episode_locator(task, model, skill, split):
    """Where the runners save a game, relative to their folder, from its (instance, repeat) pair."""
    digest, player = hashlib.sha256(skill.encode()).hexdigest(), f"{model.key}_{model.port}"
    if task == "hiddenbench":
        import hb_pipeline as hp

        return lambda k: f"runs/{player}_hidden_r{hp.ROUNDS}/{digest[:12] if skill else 'none'}/{k[0]}_r{k[1]}.json"
    if task in bl.AGENTSNET:
        return lambda k: f"{player}/{digest[:16]}/{k[0]}_r{k[1]}.json"
    base = f"runs/{player}/{digest[:16]}/{split}"
    if task == "calbench":
        import game_rollouts as gr

        data = gr.load(task)[1][split]
        return lambda k: f"{base}/{k[0]}/r{k[1]}/{data[k[0]]['task_id']}.json"
    return lambda k: f"{base}/r{k[1]}/{model.key}_p{traces.HANABI['players']}_s{k[0]}.json"


def reuse(task, model, folder):
    """Link the no-skill games that run.sh, baselines.sh or trace2skill.sh already played, if one of them has a whole split."""
    for split, repeats in {**REPEATS, "test": 3}.items():
        place = episode_locator(task, model, "", split)
        games = [place((k, r)) for k in instances(task, split) for r in range(repeats)]
        for method in ("search", "baselines", "trace2skill"):
            old = ROOT / "outputs" / method / model.key / task
            if not all((old / g).exists() for g in games):
                continue
            for g in games:
                if not (folder / g).exists():
                    (folder / g).parent.mkdir(parents=True, exist_ok=True)
                    os.link(old / g, folder / g)
            print(f"No skill, {split}: {len(games)} games are in {old.relative_to(ROOT)}", flush=True)
            break


def play(task, model, folder, skill, split, keys):
    """Games as dicts with task, score, record and feedback. Finished games are read from disk.

    The scores are the ones our own search uses. Minibatches use its partial score where a task has one, and validation
    uses the metric it selects on.
    """
    search = split == "search"
    if task == "hiddenbench":
        import hb
        import hb_pipeline as hp

        hb.RUNS = folder / "runs"
        pairs = hp.keys(keys, REPEATS[split])
        def run(items):
            return hb.run_batch(model.key, "hidden", hp.ROUNDS, skill, items, model=model)

        try:
            runs = run(pairs)
        except RuntimeError as exc:
            if not skill or "invalid vote" not in str(exc):
                raise
            # The batch runner leaves all successful repeats on disk. Isolate a persistent parse failure.
            runs = {}
            for pair in pairs:
                try:
                    runs.update(run([pair]))
                except RuntimeError as failure:
                    if "invalid vote" not in str(failure):
                        raise
                    print(f"Invalid vote for {pair}, scoring only this repeat zero", flush=True)
                    runs[pair] = None
        return [dict(task=i, score=0, record="", feedback="Invalid final vote.") if d is None else
                dict(task=i, score=d["acc"], record=hp.summarize(d, full_context=True),
                     feedback=f"{d['acc']:.0%} of the final votes were correct. The correct option was "
                              f"{hb.BENCH[i].correct_answer}.") for (i, _), d in runs.items()]
    if task in bl.AGENTSNET:
        import agentsnet_iterative as an

        exp = an.Experiment(task, int(os.getenv("AN_WORKERS", "16")), agent=model, folder=folder, stable_io=True)

        async def evaluate():
            asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(exp.workers * 8 + 8))
            return await exp.evaluate(skill or [], keys, REPEATS[split])  # cached no-skill games have an empty list

        _, games = asyncio.run(evaluate())
        return [dict(task=k, score=d["score"] if search else float(an.solved(d)), record=an.summarize(d, include_events=True),
                     feedback=f"The team {'solved' if an.solved(d) else 'did not solve'} the whole graph. Its partial score "
                              f"was {d['score']:.2f} out of 1. {d['answers'].count(None)} final answers could not be parsed.")
                for k, d in zip([k for k in keys for _ in range(REPEATS[split])], games)]
    import game_rollouts as gr

    gr.REPEATS = {**gr.REPEATS, **REPEATS}
    runner, data = gr.load(task)
    rows = gr.Rollouts(task, runner, data, folder, model).evaluate(skill, split, keys)
    metric = SEARCH[task] if search else METRICS[task][0]
    if task == "calbench":
        def feedback(r):
            return (f"The team scheduled {round(5 * r['meeting_rate'])} of 5 meetings. The score is the share of scheduled "
                    f"meetings, or 1 plus the cost score (0 to 1, higher is cheaper) if all five are scheduled.")
    else:
        def feedback(r):
            return (f"The team built {r['progress']} of 25 cards"
                    + (" and then lost its last life, which makes the final score 0." if r["lost_on_lives"] else "."))
    return [dict(task=r["task"], score=r[metric], record=bounded_trace(r["summary"]), feedback=feedback(r)) for r in rows]


class Adapter:
    """GEPA's interface to our games. An example is a (split, instance) pair, and its score the mean over repeats."""

    propose_new_texts = None

    def __init__(self, task, model, folder):
        self.task, self.model, self.folder = task, model, folder
        self.games = 0
        self.compute = Counter(new_episodes=0, cached_episodes=0, padded_episodes=0, invalid_votes=0)

    def evaluate(self, batch, candidate, capture_traces=False):
        (split,), requested = {s for s, _ in batch}, [k for _, k in batch]
        # GEPA pads incomplete epochs by repeating IDs. Play each key once, then restore
        # the sampler's exact multiplicity and order for scoring and reflection.
        keys = list(dict.fromkeys(requested))
        skill = candidate["skill"].strip()
        self.games += len(requested) * REPEATS[split]
        self.compute["padded_episodes"] += (len(requested) - len(keys)) * REPEATS[split]
        locate = episode_locator(self.task, self.model, skill, split)
        paths = [locate((k, r)) for k in keys for r in range(REPEATS[split])]
        missing = [p for p in paths if not (self.folder / p).exists()]
        self.compute["cached_episodes"] += len(paths) - len(missing)
        for attempt in range(2):
            try:
                rows = play(self.task, self.model, self.folder, skill, split, keys)
                break
            except (OpenAIError, RuntimeError) as exc:
                if not model_failure(exc):
                    raise
                require_server(self.model)
                print(f"MODEL FAILURE on {split}, attempt {attempt + 1}: {exc}", flush=True)
                if attempt:
                    self.compute["new_episodes"] += sum((self.folder / p).exists() for p in missing)
                    raise ModelFailure(f"{split} rollout failed: {exc}") from exc
        self.compute["new_episodes"] += len(missing)
        self.compute["invalid_votes"] += sum(r["feedback"] == "Invalid final vote." for r in rows)
        scores = by_task(rows, "score")
        if list(scores) != keys or Counter(r["task"] for r in rows) != dict.fromkeys(keys, REPEATS[split]):
            raise RuntimeError("Incomplete or misordered games")
        # The reflector sees the worse game of each instance, as in our own search.
        shown = {r["task"]: dict(r, mean=scores[r["task"]]) for r in worst_per_task(rows, lambda r: r["task"], lambda r: r["score"])}
        values = [float(scores[k]) for k in requested]
        print(f"{split}: {sum(values) / len(values):.3f} on {len(requested)} instances, {self.games} requested games", flush=True)
        return EvaluationBatch(outputs=values, scores=values, trajectories=[shown[k] for k in requested] if capture_traces else None)

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        examples = [{"Record of the game": t["record"],
                     "Feedback": f"{t['feedback']} Score {t['score']:.2f}, and {t['mean']:.2f} on average over "
                                 f"{REPEATS['search']} games of this instance. The best possible score is "
                                 f"{PERFECT.get(self.task, 1)}."} for t in eval_batch.trajectories]
        return {name: examples for name in components_to_update}


class Reflector:
    """The team's model as GEPA's reflection LM. Replies are saved, so that a rerun repeats the same search."""

    def __init__(self, model, client, folder):
        self.model, self.client, self.folder = model, client, folder
        self.calls = 0
        self.failure = None
        self.compute = Counter(reflection_requests=0, cached_reflections=0, invalid_reflections=0,
                               prompt_tokens=0, completion_tokens=0)

    def __call__(self, prompt):
        # GEPA catches reflection exceptions and retries them as individual proposals.
        # Stop via its callback and propagate the original exception outside the engine.
        if self.failure is None:
            try:
                return self.reflect(prompt)
            except Exception as exc:
                self.failure = exc
        return LMOutput("", finish_reason="error")

    def reflect(self, prompt):
        self.calls += 1
        path = self.folder / f"{self.calls}.json"
        digest = hashlib.sha256(json.dumps([self.model.name, self.model.port, q9_reflector.MAX_TOKENS, prompt]).encode()).hexdigest()
        saved = read(path) if path.exists() else {}
        if saved.get("digest") != digest:
            saved = dict(digest=digest, prompt=prompt, **self.ask(prompt))
            save(path, saved)  # unusable replies too, or a rerun would redraw them and leave the original search
            for key in ("prompt_tokens", "completion_tokens"):
                self.compute[key] += saved["usage"].get(key) or 0
        else:
            self.compute["cached_reflections"] += 1
        output = LMOutput(saved["reply"], finish_reason=saved["finish"])
        if parse_proposal(InstructionProposalSignature, output.strip()).text is None:
            self.compute["invalid_reflections"] += 1
            print(f"Skipping unusable reflection {self.calls} ({saved['finish']})", flush=True)
        return output

    def ask(self, prompt):
        for _ in range(3):
            try:
                self.compute["reflection_requests"] += 1
                reply = self.client.chat.completions.create(
                    model=self.model.name, messages=[dict(role="user", content=prompt)], max_tokens=q9_reflector.MAX_TOKENS,
                    seed=self.calls, extra_body={"chat_template_kwargs": {"enable_thinking": True}})
                choice = reply.choices[0]
                return dict(reply=choice.message.content or "", finish=choice.finish_reason,
                            reasoning=q9_reflector.reasoning(reply), usage=reply.usage.model_dump() if reply.usage else {})
            except (OpenAIError, IndexError) as exc:
                error = f"{type(exc).__name__}: {exc}"
        require_server(self.model)
        raise ModelFailure(f"Reflection {self.calls} failed after three requests: {error}")


def learn(task, model, folder, signature=None):
    """Run the engine from the start. Saved episodes and reflections make a rerun repeat the same search."""
    signature = signature or settings(task, model)
    cache = folder / "cache" / signature
    cache.mkdir(parents=True, exist_ok=True)
    reuse(task, model, cache)
    adapter = Adapter(task, model, cache)
    reflector = None
    try:
        with q9_reflector.client(model) as client:
            reflector = Reflector(model, client, cache / "reflections")
            result = gepa.optimize(
                seed_candidate={"skill": ""},
                trainset=[("search", k) for k in instances(task, "search")],
                valset=[("select", k) for k in instances(task, "select")],
                adapter=adapter, reflection_lm=reflector, reflection_minibatch_size=MINIBATCH,
                reflection_prompt_template=TEMPLATE.replace("{setting}", SETTING[task].replace("{label}", model.label)),
                perfect_score=PERFECT.get(task, 1), seed=SEED,
                stop_callbacks=lambda state: reflector.failure is not None or adapter.games >= BUDGET,
                logger=SimpleNamespace(log=lambda message: print(message, flush=True)))
    finally:
        # One record per attempt. Replaying prior work consumes logical budget but no new inference.
        compute = dict(settings=signature, games=adapter.games, **adapter.compute,
                       reflections=reflector.calls if reflector else 0, **(reflector.compute if reflector else {}))
        with (folder / "compute.jsonl").open("a") as log:
            print(json.dumps(compute), file=log)
        print(f"Discovery compute: {compute}", flush=True)
    if reflector.failure is not None:
        raise reflector.failure
    if reflector.calls and reflector.compute["invalid_reflections"] == reflector.calls:
        for path in reflector.folder.glob("*.json"):
            path.unlink()  # nothing was learned, so a rerun asks again
        raise ModelFailure("No parseable reflection was produced")
    best = result.best_idx
    skill = result.candidates[best]["skill"].strip()
    pool = [dict(skill=c["skill"], parents=p, dev_mean=s, dev_scores=list(v.values())) for c, p, s, v in
            zip(result.candidates, result.parents, result.val_aggregate_scores, result.val_subscores)]
    counts = dict(status="selected" if skill else "no_skill_was_best", selected=best, candidates=len(pool) - 1,
                  games=adapter.games, reflections=reflector.calls, compute=compute)
    save(folder / "selection.json", dict(task=task, model=model.name, port=model.port, settings=signature,
                                         **counts, pool=pool))
    (folder / "skill.md").write_text(skill)
    print(f"Best of {len(pool)} on validation: candidate {best}, {pool[best]['dev_mean']:.3f} "
          f"(no skill {pool[0]['dev_mean']:.3f})", flush=True)
    return skill, counts


FINAL = {"selected", "no_skill_was_best"}


def current(path, task, model, signature):
    if not path.exists():
        return None
    saved = read(path)
    if (saved.get("task"), saved.get("model"), saved.get("port"), saved.get("settings")) == (
            task, model.name, model.port, signature):
        return saved
    return None


def test(task, model, folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "test.json"
    signature = settings(task, model)
    previous = current(path, task, model, signature)
    if previous and previous["status"] in FINAL:
        print(f"{model.label} {task} is already finished. Delete {path} to run it again.", flush=True)
        return True
    identity = dict(task=task, model=model.name, port=model.port, repeats=3, settings=signature)
    cache = folder / "cache" / signature
    skill, base, scores = "", None, None
    counts = dict(selected=None, candidates=None, games=None, reflections=None)
    stage = "discovery"
    try:
        try:
            # A held-out failure must never cause reselection, even if a previous proposal
            # was truncated and would produce a different candidate when redrawn.
            selection = current(folder / "selection.json", task, model, signature)
            if selection and selection["status"] in FINAL:
                skill = selection["pool"][selection["selected"]]["skill"].strip()
                counts = {k: selection[k] for k in ("status", "selected", "candidates", "games", "reflections", "compute")}
                print(f"Resuming with frozen dev winner {counts['selected']}", flush=True)
            else:
                skill, counts = learn(task, model, folder, signature)
        except (ModelFailure, OpenAIError, RuntimeError) as exc:
            if not isinstance(exc, ModelFailure) and not model_failure(exc):
                raise
            print(f"MODEL FAILURE in discovery: {exc}", flush=True)
            counts.update(status="discovery_failure", error=str(exc))
        stage = "control"
        skills = (skill,) if skill else ()
        if task == "hiddenbench":
            runs = transfer.hiddenbench(model, cache, *skills)
        elif task in bl.AGENTSNET:
            runs = transfer.agentsnet(task, model, cache, *skills)
        else:
            runs = transfer.games(task, model, cache, *skills)
        base = next(runs)
        stage = "test"
        if skill:
            scores = next(runs)
    except (ServerDown, OpenAIError, RuntimeError) as exc:
        if not isinstance(exc, ServerDown) and not model_failure(exc):
            raise
        print(f"MODEL FAILURE during {stage}: {exc}", flush=True)
        counts.update(status=f"{stage}_failure", error=str(exc))
        if base is None:
            save(path, dict(**identity, skill=skill, **counts, no_skill_fallback=False, arms={}))
            raise
    fallback = scores is None
    if fallback:
        scores = base
    gains = None if fallback else {metric: paired(scores[metric], base[metric]) for metric in scores}
    save(path, dict(**identity, skill=skill, **counts, no_skill_fallback=fallback,
                    arms=dict(none=dict(per_task=base), gepa=dict(text="" if fallback else skill,
                                                                 per_task=scores, vs_no_skill=gains))))
    metric, unit = bl.SHOWN[task]
    note = f" (no-skill fallback, {counts['status']})" if fallback else ""
    print(f"{model.label} {metric}. No skill {bl.cell(base[metric], unit)}, GEPA {bl.cell(scores[metric], unit)}{note}")
    return counts["status"] in FINAL


def report(model, out):
    lines = [f"# GEPA, {model.label}", "",
             "Test instances × 3 repeats. ± is half of the 95% bootstrap interval over instances.",
             "An asterisk marks a no-skill dev winner. RETRY marks a model failure and shows the control if available.",
             "Requested episodes include search, dev, cache hits and padding. See each task's compute.jsonl for all attempts.", "",
             "| Task | No skill | GEPA | Change | Accepted skills | Requested episodes | Words |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for task in bl.TASKS:
        metric, unit = bl.SHOWN[task]
        path = out / task / "test.json"
        saved = current(path, task, model, settings(task, model))
        cells = ["stale settings" if path.exists() else "not finished"] + [""] * 5
        if saved:
            retry = saved["status"] not in FINAL
            if not saved["arms"]:
                cells = ["unavailable", f"RETRY ({saved['status']})"] + ["—"] * 4
            else:
                base, scores = (saved["arms"][arm]["per_task"][metric] for arm in ("none", "gepa"))
                note = f" RETRY ({saved['status']})" if retry else " *" if saved["no_skill_fallback"] else ""
                change = "—"
                if not saved["no_skill_fallback"]:
                    change = bl.cell({k: scores[k] - base[k] for k in base}, unit)
                    if not change.startswith("-"):
                        change = "+" + change
                cells = [bl.cell(base, unit), bl.cell(scores, unit) + note, change,
                         *[str(saved[k]) if saved[k] is not None else "—" for k in ("candidates", "games")],
                         str(len(saved["skill"].split())) if saved["skill"] else "—"]
        lines.append(f"| {task}, {metric}{' (%)' if unit == '%' else unit} | " + " | ".join(cells) + " |")
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def export(model, out, library):
    """Copy completed source skills into the transfer library without overwriting curated files."""
    codes = dict(hiddenbench="hb", matching="an-m", coloring="an-c", vertex_cover="an-v", calbench="cb", hanabi="hi")
    conflicts = []
    for task, code in codes.items():
        folder = out / task
        signature = settings(task, model)
        result = current(folder / "test.json", task, model, signature)
        if not result or result["status"] not in FINAL:
            print(f"{task}: skipped unfinished, failed or stale result")
            continue
        selection = current(folder / "selection.json", task, model, signature)
        if not selection or selection["selected"] != result["selected"]:
            raise ValueError(f"{task}: inconsistent selection and test results")
        pool = selection["pool"]
        index = selection["selected"]
        if pool[index]["skill"].strip() != result["skill"]:
            raise ValueError(f"{task}: selected skill differs from tested skill")
        if not result["skill"]:
            index = max((i for i, c in enumerate(pool) if c["skill"].strip()),
                        key=lambda i: pool[i]["dev_mean"], default=None)
            if index is None:
                print(f"{task}: no nonempty dev candidate")
                continue
        text = pool[index]["skill"].strip()
        path = library / model.key / "GEPA" / f"{model.key}_GEPA_{code}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.read_text().strip() != text:
            conflicts.append(str(path))
            continue
        if not path.exists():
            with path.open("x") as dest:
                dest.write(text + "\n")
        print(f"{path} ({'final' if result['skill'] else 'best on dev'}, candidate {index})")
    if conflicts:
        sys.exit("Kept existing skills with different text: " + ", ".join(conflicts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["check", "test", "report", "export"])
    parser.add_argument("task", choices=bl.TASKS, nargs="?")
    args = parser.parse_args()
    model = resolve(os.environ["COORD_DEFAULT"])
    if not model.local:
        parser.error("GEPA runs on local models only")
    out = ROOT / os.environ.get("SEARCH_OUT", f"outputs/gepa/{model.key}")
    if args.stage == "export":
        return export(model, out, ROOT / "final_skills")
    if args.stage == "report":
        return report(model, out)
    if not args.task:
        parser.error("Name a task")
    apply_effort([model], json_follow_up=False)
    if args.stage == "check":
        print(f"{args.task} ready, {len(instances(args.task, 'search'))} search and {len(instances(args.task, 'select'))} "
              f"validation instances, {BUDGET} games")
    else:
        if not test(args.task, model, out / args.task):
            sys.exit(f"{args.task} needs a retry. The no-skill fallback is marked in test.json.")


if __name__ == "__main__":
    main()
