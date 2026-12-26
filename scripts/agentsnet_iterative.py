import asyncio
import hashlib
import json
import os
from pathlib import Path
import random
import re
from statistics import mean
import sys

import networkx as nx
import model_registry as registry
from reflector_examples import worst_per_task

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "external/agentsnet"))
import LiteralMessagePassing as lmp
import utils
import agentsnet_protocol as protocol
import confirmation
import mutations

OUT = ROOT / "data"
TASKS = dict(matching=lmp.Matching, coloring=lmp.Coloring, vertex_cover=lmp.VertexCover)
STABLE_TASKS = {key: type("Stable" + cls.__name__, (protocol.StableIO, cls), {}) for key, cls in TASKS.items()}


ROUNDS = 5
MODELS = {k: model.name for k, model in registry.MODELS.items()}


OBJECTIVES = {
    "matching": "Each agent names a neighbor who names it back, or answers 'None'. No edge may have two 'None' endpoints.",
    "coloring": "Adjacent agents must choose different groups. The number of groups is maximum degree plus one.",
    "vertex_cover": "Every edge needs at least one Yes endpoint. Every Yes needs at least one No neighbor.",
}


def read(path):
    return json.loads(path.read_text())


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    tmp.replace(path)


def graphs():
    return read(OUT / "graphs.json")


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def validate_graphs(data):
    expected = {
        f"{split}_{kind}_{i}"
        for split, n in [("search", 6), ("select", 5), ("test", 10)]
        for kind in ("ws", "ba", "dt")
        for i in range(n)
    }
    if set(data) != expected:
        raise ValueError("Incorrect graph splits")
    seen = []
    for k, d in data.items():
        g = nx.node_link_graph(d, edges="edges")
        names = {n["name"] for n in d["nodes"]}
        if (
            list(g) != list(range(8))
            or len(names) != 8
            or not names.issubset(utils.names)
            or not nx.is_connected(g)
            or any(nx.is_isomorphic(g, old) for old in seen)
        ):
            raise ValueError(f"Invalid or repeated graph {k}")
        seen.append(g)


def render(rules):
    if isinstance(rules, str):
        return rules  # Fixed control text
    if not rules:
        return ""
    return "COORDINATION RULES\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1))


# Characters of each message the reflector sees. Was 100 until 2026-12-23, which cut most coloring and
# vertex cover messages; 1000 keeps essentially all of them whole. Longer messages end with CUT_MARK.
REFLECTOR_MSG_CHARS = 1000
CUT_MARK = " [cut]"


def clip(text, cap, mark=CUT_MARK):
    return text if len(text) <= cap else text[:cap] + mark


def generation_events(history, answer, parse_messages=lmp.parse_messages):
    """Describe outgoing failures without exposing the agent's reasoning or unsent text."""
    events = []
    round_no, final, retry = 1, False, False
    for m in history:
        data = m["data"]
        if m["type"] == "human":
            text = data["content"]
            retry = text.startswith(("Your messages could not be parsed", "Your answer could not be parsed"))
            if text.startswith("These are the messages"):
                round_no += 1
            elif text.startswith("Message passing has finished"):
                final = True
        elif m["type"] == "ai":
            turn = "final answer" if final else f"outgoing round {round_no}"
            if data.get("response_metadata", {}).get("finish_reason") == "length":
                events.append(f"{turn}{' retry' if retry else ''} hit the token limit")
            if retry:
                if final:
                    outcome = "missing answer" if answer is None else "recovered"
                else:
                    outcome = "no messages sent" if parse_messages(data["content"]) is None else "recovered"
                events.append(f"{turn} parse failed, retry: {outcome}")
    return events


def summarize(d, cap=REFLECTOR_MSG_CHARS, mark=CUT_MARK, *, include_events=False):
    # Read delivered messages instead of guessing which AI replies passed the parser.
    lines = [f"partial score={d['score']}, solved={solved(d)}"]
    g = nx.node_link_graph(d["graph"], edges="edges")
    stable = d.get("protocol") == protocol.VERSION
    parse = protocol.parse_messages if stable else lmp.parse_messages
    for n, answer in zip(d["graph"]["nodes"], d["answers"]):
        name = n["name"]
        neighbors = [g.nodes[i]["name"] for i in g.neighbors(n["id"])]
        history = d["transcripts"][name]
        events = generation_events(history, answer, parse) if include_events else []
        detail = " Generation events: " + ". ".join(events) + "." if events else ""
        lines.append(f"{name} neighbors {neighbors} answered {answer!r}.{detail} Received by round:")
        if stable:
            for delivery in d["deliveries"][name]:
                lines.append(
                    " | ".join(f"{sender}: {clip(msg, cap, mark)}" for sender, msg in delivery.items())
                    or "(silent)"
                )
            continue
        for m in history:
            if m["type"] != "human":
                continue
            text = m["data"]["content"]
            if text.startswith(("These are the messages", "Message passing has finished")):
                messages = re.findall(r"Message from (.*?):\n\n(.*?)(?:\n\n|$)", text, re.S)
                lines.append(
                    " | ".join(f"{sender}: {clip(msg, cap, mark)}" for sender, msg in messages) or "(silent)"
                )
    return "\n".join(lines)


(MAX_RULES, MAX_WORDS), MIN_WORDS = mutations.LIMITS["agentsnet"], mutations.MIN_WORDS

# Benchmark names that are also ordinary English words; only their capitalized form counts as a name.
# Every other name is matched in any case. Possessives and plurals count too (James's, Marys).
WORD_NAMES = {
    "Mark",
    "Frank",
    "Jack",
    "Christian",
    "Grace",
    "Amber",
    "Carol",
    "Heather",
    "Jean",
    "Mason",
    "Terry",
}


def names_in(text, vocabulary=None):
    """Agent names (the benchmark's full name list) that appear in text. A rule naming any agent is
    instance-specific, so the search rejects it no matter which graph the name came from."""
    return sorted(
        n
        for n in (vocabulary or utils.names)
        if re.search(r"\b" + re.escape(n) + r"(?:'s|s)?\b", text, 0 if n in WORD_NAMES else re.I)
    )


def edit_rules(rules, edit, names=None, *, operator="local"):
    new = mutations.apply(rules, edit, operator)
    if new is None:
        return None
    if len(new) > MAX_RULES or any(not MIN_WORDS <= len(s.split()) <= MAX_WORDS for s in new):
        return None
    if names_in(render(new), names):
        return None
    return new


def paired(scores, base):
    if not scores or scores.keys() != base.keys():
        raise ValueError("Paired comparison needs the same nonempty graph set")
    delta = [scores[k] - base[k] for k in sorted(base)]
    rng = random.Random(2026)
    samples = sorted(mean(rng.choices(delta, k=len(delta))) for _ in range(10000))
    return dict(
        graphs=len(delta),
        baseline=mean(base.values()),
        skill=mean(scores.values()),
        gain=mean(delta),
        ci=[samples[250], samples[9749]],
    )


def parent_batch(cands, keys, it):
    rng = random.Random(2026 + it)
    pool = []
    # Parents are drawn from the per-graph best by the discovery objective (partial score when stored).
    for key in keys:
        best = max(c["partial"][key] for c in cands.values())
        pool.extend(cid for cid, c in cands.items() if c["partial"][key] == best)
    return rng.choice(pool), rng.sample(keys, 3)


def score_ci(values_by_graph):
    """Mean and 95% bootstrap interval of an arm's own score, resampling graphs (reps of a graph stay together)."""
    groups = list(values_by_graph)
    rng = random.Random(2026)
    samples = sorted(mean(x for g in rng.choices(groups, k=len(groups)) for x in g) for _ in range(10000))
    return dict(mean=mean(x for g in groups for x in g), ci=[samples[250], samples[9749]])


def diagnostics(episodes, keys=None, reps=None):
    out = dict(
        episodes=len(episodes),
        partial=mean(d["score"] for d in episodes),
        official_solved=mean(d["score"] == 1 for d in episodes),
        invalid_episodes=sum(None in d["answers"] for d in episodes),
        invalid_answers=sum(d["answers"].count(None) for d in episodes),
    )
    if keys and reps and len(episodes) == len(keys) * reps:
        # evaluate() returns episodes key by key, reps in order
        by_graph = [episodes[i * reps : (i + 1) * reps] for i in range(len(keys))]
        out["solved_score"] = score_ci([[float(solved(d)) for d in g] for g in by_graph])
        out["partial_score"] = score_ci([[d["score"] for d in g] for g in by_graph])
    return out


def partial(episodes):
    return mean(d["score"] for d in episodes) if episodes else 0.0


def partial_by_key(keys, reps, episodes):
    # evaluate() returns episodes in key-major order with reps repeats per key.
    if not episodes:
        return {k: 0.0 for k in keys}
    return {k: mean(d["score"] for d in episodes[i * reps : (i + 1) * reps]) for i, k in enumerate(keys)}


def solved(d):
    # The original cover scorer may give 1 to a missing answer adjacent to Yes.
    return d["score"] == 1 and None not in d["answers"]


def frozen(path):
    if not path.exists():
        raise RuntimeError(f"Missing {path.name}. Finish the previous stage first.")
    return read(path)


class Experiment:
    def __init__(
        self, task, workers, reflector=None, *, agent, folder, stable_io=False
    ):
        self.task = task
        self.stable_io = stable_io
        self.agent, self.reflector = agent, reflector
        self.folder = folder
        self.data = graphs()
        validate_graphs(self.data)
        self.limit = asyncio.Semaphore(workers)
        self.workers = workers
        self.usage = self.folder / "usage.jsonl"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.spent = (
            sum(json.loads(line)["usd"] for line in self.usage.read_text().splitlines())
            if self.usage.exists()
            else 0
        )

    def account(self, label, inp, out):
        # Same rates as hb.py, conservatively charge cached input at full rate.
        usd = (inp * 0.10 + out * 0.50) / 1e6
        self.spent += usd
        with self.usage.open("a") as f:
            print(json.dumps(dict(label=label, input=inp, output=out, usd=usd)), file=f)

    def keys(self, split):
        return [k for k in self.data if k.startswith(split + "_")]

    async def episode(self, team, folder, key, rep, rules):
        path = folder / f"{key}_r{rep}.json"
        async with self.limit:
            if path.exists():
                d = read(path)
                if (
                    d.get("protocol") != (protocol.VERSION if self.stable_io else None)
                    or d["rules"] != rules
                    or d["graph"] != self.data[key]
                    or d["task"] != self.task
                    or d["team"] != team
                    or d.get("model") != MODELS[team]
                ):
                    raise RuntimeError(f"Incompatible cached episode {path}")
                return d
            if team == "luna" and self.spent >= 29:
                raise RuntimeError("Luna budget stopping threshold reached")
            graph = nx.node_link_graph(self.data[key], edges="edges")
            game_type = (STABLE_TASKS if self.stable_io else TASKS)[self.task]
            game = game_type(graph, ROUNDS, model_name=MODELS[team], model_provider="openai")
            await game.bootstrap()
            answers = await game.pass_messages()
            try:
                score = game.get_score(answers)
            except ZeroDivisionError:
                score = 0
            transcripts = game.get_transcripts()
            if team == "luna":
                calls = [
                    m["data"].get("usage_metadata")
                    for msgs in transcripts.values()
                    for m in msgs
                    if m["type"] == "ai"
                ]
                if not calls or not all(calls):
                    raise RuntimeError("Missing Luna usage metadata")
                self.account(
                    path.name, sum(c["input_tokens"] for c in calls), sum(c["output_tokens"] for c in calls)
                )
            d = dict(
                graph=self.data[key],
                task=self.task,
                team=team,
                model=MODELS[team],
                rules=rules,
                answers=answers,
                score=score,
                transcripts=transcripts,
            )
            if self.stable_io:
                d["protocol"] = protocol.VERSION
                d["deliveries"] = game.deliveries
            save(path, d)
            print(team, key, rep, score, flush=True)
            return d

    async def evaluate(self, rules, keys, reps, team=None):
        team = team or self.agent.key
        model = self.agent if team == self.agent.key else registry.resolve(team)
        skill = render(rules)
        digest = hashlib.sha256(skill.encode()).hexdigest()[:16]
        folder = self.folder / f"{team}_{model.port}" / digest
        folder.mkdir(parents=True, exist_ok=True)
        if skill:
            (folder / "skill.md").write_text(skill)
            os.environ["AGENTSNET_SKILL_FILE"] = str(folder / "skill.md")
        else:
            os.environ.pop("AGENTSNET_SKILL_FILE", None)
        os.environ.pop("OPENAI_API_BASE", None)
        if model.local:
            os.environ.update(
                OPENAI_API_KEY="local",
                OPENAI_BASE_URL=model.url,
                AGENTSNET_MAX_TOKENS="8192",
                AGENTSNET_EXTRA_BODY='{"chat_template_kwargs":{"enable_thinking":false}}',
            )
        else:
            os.environ.update(OPENAI_API_KEY=model.api_key(), OPENAI_BASE_URL=model.url)
            for var in ("AGENTSNET_MAX_TOKENS", "AGENTSNET_EXTRA_BODY"):
                os.environ.pop(var, None)
        eps = await asyncio.gather(
            *(self.episode(team, folder, k, r, rules) for k in keys for r in range(reps))
        )
        scores = {k: mean(solved(d) for d in eps[i * reps : (i + 1) * reps]) for i, k in enumerate(keys)}
        return scores, eps

    def propose(self, it, rules, episodes, operator="local"):
        path = self.folder / f"edit_{it}.json"
        worst = worst_per_task(episodes, lambda d: fingerprint(d["graph"]), lambda d: (solved(d), d["score"]))
        examples = "\n\n".join(summarize(d, include_events=True) for d in worst)
        unmatched = " The literal answer 'None' is a valid unmatched choice." if self.task == "matching" else ""
        local = operator == "local"
        instruction = "Propose one general edit." if local else mutations.instruction(operator, rules)
        prompt = f"""Improve general coordination rules given to every {self.agent.label} agent on AgentsNet {self.task}.
Agents can only message neighbors, synchronously, with five deliveries before answering.
Success requires the entire graph to be solved. Each transcript lists incoming messages per agent in order. A message ending in [cut] was longer than shown.
Task: {OBJECTIVES[self.task]}
Each graph appears once, showing its worst repeat under the current rules. Generation events flag token limits and parse retries separately from delivered messages. A token limit alone does not imply a parse failure.
An unparsed final answer is shown as None and fails the episode.{unmatched}
Only propose coordination behavior. Do not change the output format or encode an instance-specific solution.
Current rules: {render(rules) or "(none)"}
{examples}

IMPORTANT: Every rule must be executable using only information available to the individual agent at the time of execution. You, as the reflector, have access to privileged information that individual agents do not possess, including the complete graph structure, all agents' communications and their final answers. Each agent initially knows only its own identity, its immediate neighbors, the total number of agents and the information provided in its task description. Additional information must be obtained through the permitted communication channels within the available rounds. Before proposing an edit, verify that an agent could follow it literally without access to privileged information.

Find a recurrent coordination failure. {instruction} Do not name specific agents or graphs.
Never write a personal name anywhere in a rule, including names that are also ordinary words (such as Mark,
Frank or Grace at the start of a sentence); refer to agents by their role instead. Edits with a name are rejected.
Each rule has at most {MAX_WORDS} words. There are at most {MAX_RULES} rules.
Write each rule as plain sentences, without numbering or bullet points.

{(mutations.edit_output if local else mutations.skill_output)(MAX_RULES, MAX_WORDS)}"""
        identity = dict(
            operator=operator,
            reflector=self.reflector.key,
            model=self.reflector.name,
            port=self.reflector.port,
        )

        def request(prompt):
            if self.reflector.local:
                import q9_reflector

                resp = q9_reflector.propose(self.client, prompt, self.reflector, operator=operator)
            else:
                resp = self.client.chat.completions.create(
                    model=MODELS["luna"],
                    messages=[dict(role="user", content=prompt)],
                    response_format={"type": "json_object"},
                )
                self.account(f"edit{it}", resp.usage.prompt_tokens, resp.usage.completion_tokens)
            result = dict(
                raw=resp.choices[0].message.content,
                finish=resp.choices[0].finish_reason,
                usage=resp.usage.model_dump() if resp.usage else {},
            )
            if self.reflector.local:
                result["reasoning"] = q9_reflector.reasoning(resp)
            return result

        def validate(edit):
            return "invalid rules" if edit_rules(rules, edit, operator=operator) is None else ""

        record = mutations.propose_with_retry(path, save, prompt, identity, request, validate)
        return record["edit"]

    async def discover(self, operators):
        state = self.folder / "state.json"
        st = read(state) if state.exists() else dict(cands={}, iters=[])
        cands = st["cands"]
        keys = self.keys("search")
        if not cands:
            scores, eps = await self.evaluate([], keys, 2)
            cands["c0"] = dict(rules=[], scores=scores, partial=partial_by_key(keys, 2, eps))
            save(state, st)
        limit = len(operators)
        while len(st["iters"]) < limit and self.spent < 15:
            it = len(st["iters"])
            operator = operators[it]
            parent, batch = parent_batch(mutations.parents(cands, operator), keys, it)
            rules = cands[parent]["rules"]
            scores, eps = await self.evaluate(rules, batch, 2)
            edit = self.propose(it, rules, eps, operator)
            child = edit_rules(rules, edit, operator=operator)
            rec = dict(
                it=it, operator=operator, parent=parent, batch=batch, edit=edit, result="invalid or duplicate"
            )
            if child is None and isinstance(edit, dict):
                names = names_in(str(edit.get("rule") or edit.get("rules") or ""))
                if names:
                    rec["result"] = "invalid: names " + ", ".join(names)
            if child is not None and all(child != c["rules"] for c in cands.values()):
                new, new_eps = await self.evaluate(child, batch, 2)
                rec.update(
                    before=mean(scores.values()),
                    after=mean(new.values()),
                    before_partial=partial(eps),
                    after_partial=partial(new_eps),
                    result="rejected",
                )
                # Discovery hill-climbs on the partial score (share of correct nodes); the solve rate breaks ties.
                # Selection and test still use the solve rate.
                if (rec["after_partial"], rec["after"]) > (rec["before_partial"], rec["before"]):
                    full, full_eps = await self.evaluate(child, keys, 2)
                    full_partial = partial_by_key(keys, 2, full_eps)
                    rec["confirmation"] = confirmation.compare(keys, cands[parent]["partial"], full_partial)
                    if not rec["confirmation"]["passed"]:
                        rec["result"] = "rejected on confirmation"
                    else:
                        cid = f"c{len(cands)}"
                        cands[cid] = dict(rules=child, scores=full, partial=full_partial)
                        rec["result"] = cid
            st["iters"].append(rec)
            save(state, st)
            print(it, rec, flush=True)
        st["stop"] = "iteration limit" if len(st["iters"]) == limit else "reflection budget"
        save(self.folder / "discovery.json", st)

    async def select(self):
        discovery = frozen(self.folder / "discovery.json")
        if len(discovery["iters"]) != mutations.ITERATIONS:
            raise RuntimeError("Finish discovery before selection")
        cands = discovery["cands"]
        # Shortlist by the full search split's partial score.
        ranked = sorted(
            (k for k in cands if k != "c0"), key=lambda k: (-mean(cands[k]["partial"].values()), int(k[1:]))
        )[:3]
        gains = {}
        if ranked:
            keys = self.keys("select")
            baseline, eps = await self.evaluate([], keys, 4)
            stats = {"baseline": diagnostics(eps, keys, 4)}
            for cid in ranked:
                scores, eps = await self.evaluate(cands[cid]["rules"], keys, 4)
                gains[cid] = paired(scores, baseline)
                stats[cid] = diagnostics(eps, keys, 4)
        else:
            stats = {}
        best = max((k for k in gains if gains[k]["gain"] > 0), key=lambda k: gains[k]["gain"], default=None)
        rules = cands[best]["rules"] if best else []
        for cid in ranked:
            if names_in(render(cands[cid]["rules"])):
                raise RuntimeError(f"Candidate {cid} contains an agent name")
        if best:
            (self.folder / "finalist.md").write_text(render(rules))
        result = dict(
            discovery=fingerprint(discovery), gains=gains, diagnostics=stats, finalist=best, rules=rules
        )
        save(self.folder / "selection.json", result)
        print(result, flush=True)

    async def transfer(self, teams, selection_dir):
        source = selection_dir
        selection = frozen(source / "selection.json")
        discovery = frozen(source / "discovery.json")
        if selection["discovery"] != fingerprint(discovery):
            raise RuntimeError("Selection does not match discovery")
        best = selection["finalist"]
        if names_in(render(selection["rules"])):
            raise RuntimeError("Finalist contains an agent name")
        rules = selection["rules"]
        if not best:
            print("No positive selection gain. Skipping transfer.")
            save(self.folder / "test.json", dict(status="no finalist", finalist=None))
            return
        if rules != discovery["cands"][best]["rules"] or selection["gains"][best]["gain"] <= 0:
            raise RuntimeError("Inconsistent selection")
        await self.test_skill(teams, best, rules, fingerprint(selection))

    async def test_skill(self, teams, best, rules, selection_hash):
        keys = self.keys("test")
        results = dict(finalist=best, rules=rules, selection=selection_hash)
        for team in teams:
            arms = {"baseline": [], "skill": rules}
            scores, stats = {}, {}
            for name, text in arms.items():
                scores[name], eps = await self.evaluate(text, keys, 3, team)
                stats[name] = diagnostics(eps, keys, 3)
            comparisons = {
                f"skill_vs_{k}": paired(scores["skill"], v) for k, v in scores.items() if k != "skill"
            }
            results[team] = dict(comparisons=comparisons, diagnostics=stats, per_graph=scores)
            save(self.folder / f"{team}_test.json", results[team])
            print(team, comparisons, flush=True)
        save(self.folder / "test.json", results)
