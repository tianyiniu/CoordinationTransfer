import json, os, random, re, sys, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hb  # noqa: E402
import confirmation
import mutations
import q9_reflector
from model_registry import resolve
from reflector_examples import worst_per_task
from openai import OpenAI  # noqa: E402

OUT = hb.ROOT / "outputs/hiddenbench"
ROUNDS = 15
SEARCH_REPS, SELECT_REPS, TEST_REPS = 2, 4, 3
MINIBATCH = 3
MAX_ITERS = mutations.ITERATIONS
SEARCH_CAP = 15.0  # luna dollars (cumulative) after which searches stop proposing
HARD_CAP = 30.0  # luna dollars (cumulative) after which nothing new runs
(MAX_RULES, MAX_WORDS), MIN_WORDS = mutations.LIMITS["hiddenbench"], mutations.MIN_WORDS


def log(msg, arm="main"):
    line = f"{time.strftime('%F %T')} [{arm}] {msg}"
    print(line, flush=True)
    with open(OUT / "pipeline.log", "a") as f:
        f.write(line + "\n")


def jload(p, default=None):
    return json.loads(Path(p).read_text()) if Path(p).exists() else default


def jsave(p, d):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(p)


def render(rules):
    if not rules:
        return ""
    return "DISCUSSION RULES (follow them in this discussion):\n" + "\n".join(
        f"{k + 1}. {r}" for k, r in enumerate(rules)
    )


def splits():
    return jload(hb.ROOT / "data/hiddenbench.json")


def keys(ids, reps):
    return [(i, r) for i in ids for r in range(reps)]


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def per_task(res):
    by = {}
    for (i, r), d in res.items():
        by.setdefault(i, []).append(d["acc"])
    return {i: mean(v) for i, v in by.items()}


def paired(a, b, B=10000, seed=0):
    """Mean of a-b over tasks (per-task means over reps) with a 95% bootstrap interval over tasks."""
    ta, tb = per_task(a), per_task(b)
    assert ta.keys() == tb.keys(), "unpaired"
    d = [ta[i] - tb[i] for i in sorted(ta)]
    rng = random.Random(seed)
    bs = sorted(mean([rng.choice(d) for _ in d]) for _ in range(B))
    return mean(d), bs[int(0.025 * B)], bs[int(0.975 * B) - 1]


def check_budget(cap):
    c = hb.cost()
    if c > cap:
        raise BudgetStop(f"luna spend ${c:.2f} > ${cap:.2f}")
    return c


class BudgetStop(Exception):
    pass


# Characters of each discussion post the reflector sees. Was 260 until 2026-12-23, which cut 97% of 9B posts;
# 1000 cuts about 1%. Longer posts end with " [cut]".
REFLECTOR_MSG_CHARS = 1000


def summarize(d, cap=REFLECTOR_MSG_CHARS, *, full_context=False):
    # SkillOpt uses the original summary. Iterative discovery requests full context.
    task = hb.BENCH[d["task_id"]]
    description = task.description if full_context else task.description[:600]
    lines = [
        f"Scenario: {description}",
        f"Options: {', '.join(task.possible_answers)}; correct: {task.correct_answer}",
    ]
    if full_context:
        lines.append("Shared facts:")
        lines.extend(f"- {fact}" for fact in task.shared_information)
    lines.append("Private fact of each person:")
    for a in d["fact_assignments"]:
        facts = "; ".join(a["assigned_hidden_information"])
        lines.append(f"- {a['agent']} ({a.get('model')}): {facts if full_context else facts[:300]}")
    lines.append("Initial votes: " + ", ".join(f"{v['agent']}={v['vote']}" for v in d["initial_votes"]))
    lines.append("Discussion:")
    for m in d["discussion_transcript"]:
        lines.append(
            f"[r{m['round']}] {m['agent']}: {m['response'] if len(m['response']) <= cap else m['response'][:cap] + ' [cut]'}"
        )
    lines.append(
        "Final votes: "
        + ", ".join(f"{v['agent']}={v['vote']}" for v in d["final_votes"])
        + f"  (score {d['acc']:.2f})"
    )
    return "\n".join(lines)


REFLECT = """You are improving a short list of discussion rules that is added to the system prompt of every member of a group of LLM agents.

The setting: a group of {n} agents must choose one option. Everyone sees the same shared facts, and each agent also holds one private fact that only it can see. Each agent sees its facts as one shuffled list and is not told which of them is private. The shared facts point to a wrong option; the correct option only becomes clear when the private facts are pooled and weighed. The agents talk for {rounds} rounds (one or two sentences per turn, each agent sees the others' latest messages), then each votes. The score is the share of agents whose final vote is correct. Team: {team}.

Current rules:
{rules}

Below are {k} discussions run with the current rules, one per scenario, worst first. Each is the lowest-scoring repeat for that scenario. A post ending in [cut] was longer than shown.

{episodes}

Find a failure in how the group shared, questioned or weighed information that recurs across these discussions{instruction} The rules must be general discussion behaviour that would apply to any such group decision: never mention scenario-specific names, places, options or facts. Each rule has at most {max_words} words. There are at most {max_rules} rules. Write each rule as plain sentences, without numbering or bullet points.{local_options}

{output}"""


def answers_in(text):
    return [
        a
        for a in {x for t in hb.BENCH.values() for x in t.possible_answers}
        if re.search(r"(?<![A-Za-z])" + re.escape(a) + r"(?![A-Za-z])", text)
    ]


def propose(arm, rules, eps, it, reflector=None, operator="local"):
    reflector = reflector or resolve(arm)
    eps = worst_per_task(eps, lambda d: d["task_id"], lambda d: d["acc"])
    local = operator == "local"
    instruction = (
        ", and propose ONE edit to the rules that would prevent it."
        if local
        else ". " + mutations.instruction(operator, rules)
    )
    prompt = REFLECT.format(
        n="3 or 4",
        rounds=ROUNDS,
        team=("all agents are " + resolve(arm).label),
        instruction=instruction,
        output=(mutations.edit_output if local else mutations.skill_output)(MAX_RULES, MAX_WORDS),
        local_options=" You may add a rule, replace one, or remove one." if local else "",
        rules=render(rules) or "(none yet)",
        k=len(eps),
        episodes="\n\n".join(
            f"=== Discussion {j + 1}\n{summarize(d, full_context=True)}" for j, d in enumerate(eps)
        ),
        max_words=MAX_WORDS,
        max_rules=MAX_RULES,
    )
    path = OUT / f"edit_{it}.json"
    identity = dict(operator=operator, model=reflector.name, port=reflector.port)

    def request(prompt):
        if reflector.local:
            r = q9_reflector.propose(q9_reflector.client(reflector), prompt, reflector, operator=operator)
        else:
            client = OpenAI(api_key=reflector.api_key(), base_url=reflector.url, timeout=600)
            r = client.chat.completions.create(
                model=reflector.name,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
            )
        usage = r.usage.model_dump() if r.usage else {}
        if not reflector.local:  # counted by hb.cost
            calls = hb.RUNS / "reflector" / arm / "calls"
            calls.mkdir(parents=True, exist_ok=True)
            with open(calls / f"it{it}.jsonl", "a") as f:
                f.write(json.dumps({"model": reflector.key, "usage": usage}) + "\n")
        return dict(
            raw=r.choices[0].message.content,
            finish=r.choices[0].finish_reason,
            usage=usage,
            reasoning=q9_reflector.reasoning(r) if reflector.local else "",
        )

    def validate(edit):
        new = mutations.apply(rules, edit, operator)
        if new is None:
            return "malformed edit"
        if len(new) > MAX_RULES or any(len(x.split()) > MAX_WORDS for x in new):
            return "too many rules or words"
        if any(len(x.split()) < MIN_WORDS for x in new):
            return "rule too short"
        leak = answers_in(" ".join(new))
        return f"mentions task options {leak[:3]}" if leak else ""

    record = mutations.propose_with_retry(path, jsave, prompt, identity, request, validate)
    e = record["edit"]
    if record["validation_error"]:
        return None, e, record["validation_error"]
    new = mutations.apply(rules, e, operator)
    if new == rules:
        return None, e, "no change"
    return new, e, ""


# ---------------- search ----------------
def search(arm, model, reflector, operators):
    S = splits()
    team = arm
    sp = OUT / "state.json"
    st = jload(sp, {"cands": {}, "iters": []})
    K = keys(S["search"], SEARCH_REPS)

    def evaluate(rules):
        res = hb.run_batch(team, "hidden", ROUNDS, render(rules), K, model=model)
        return {
            "rules": rules,
            "tasks": {str(i): v for i, v in per_task(res).items()},
            "mean": mean([d["acc"] for d in res.values()]),
        }

    if "c0" not in st["cands"]:
        st["cands"]["c0"] = evaluate([])
        log(f"c0 on search set: {st['cands']['c0']['mean']:.3f} rules=0", arm)
        jsave(sp, st)
    rng = random.Random(3 if arm == "luna" else 1)
    # Replay one weighted parent draw and one minibatch per completed iteration.
    # This also restores the original stream for checkpoints without an RNG state.
    for _ in st["iters"]:
        rng.random()
        rng.sample(S["search"], MINIBATCH)
    while len(st["iters"]) < len(operators):
        it = len(st["iters"])
        try:
            check_budget(SEARCH_CAP)
        except BudgetStop as e:
            log(f"search stopped: {e}", arm)
            break
        cands = st["cands"]
        operator = operators[it]
        eligible = mutations.parents(cands, operator)
        tasks = [str(i) for i in S["search"]]
        # Pareto front over search tasks: candidates that are best on at least one task; pick in proportion to wins
        wins = {}
        for t in tasks:
            best = max(c["tasks"][t] for c in eligible.values())
            for cid, c in eligible.items():
                if c["tasks"][t] == best:
                    wins[cid] = wins.get(cid, 0) + 1
        pool = sorted(wins)
        parent = rng.choices(pool, weights=[wins[c] for c in pool])[0]
        batch = rng.sample(S["search"], MINIBATCH)
        bk = keys(batch, SEARCH_REPS)
        prules = cands[parent]["rules"]
        pres = hb.run_batch(team, "hidden", ROUNDS, render(prules), bk, model=model)
        new, edit, why = propose(arm, prules, list(pres.values()), it, reflector, operator)
        rec = {
            "it": it,
            "operator": operator,
            "parent": parent,
            "batch": batch,
            "edit": edit,
            "time": time.strftime("%F %T"),
        }
        if new is None:
            rec["result"] = "invalid: " + why
        elif any(new == c["rules"] for c in cands.values()):
            rec["result"] = "duplicate"
        else:
            cres = hb.run_batch(team, "hidden", ROUNDS, render(new), bk, model=model)
            ps, cs = sum(d["acc"] for d in pres.values()), sum(d["acc"] for d in cres.values())
            rec.update({"parent_mb": ps, "child_mb": cs})
            if cs - ps > 1e-12:
                candidate = evaluate(new)
                rec["confirmation"] = confirmation.compare(tasks, cands[parent]["tasks"], candidate["tasks"])
                if not rec["confirmation"]["passed"]:
                    rec["result"] = "rejected on confirmation"
                else:
                    cid = f"c{len(cands)}"
                    cands[cid] = candidate
                    log(f"{cid} on search set: {candidate['mean']:.3f} rules={len(new)}", arm)
                    rec["result"] = f"accepted as {cid}"
            else:
                rec["result"] = "not better on minibatch"
        # Commit an accepted candidate and its iteration in the same checkpoint.
        st["iters"].append(rec)
        jsave(sp, st)
        log(f"iter {it} {operator} parent {parent} -> {rec['result']} | {json.dumps(edit)[:200]}", arm)
    if len(st["iters"]) == len(operators):
        jsave(OUT / "discovery.json", st)
    log(f"SEARCH DONE iters={len(st['iters'])} cands={len(st['cands'])} spend=${hb.cost():.2f}", arm)


# ---------------- selection ----------------
def select(arm, model=None):
    team = model.key if model else arm
    S = splits()
    st = jload(OUT / "discovery.json")
    if not st or len(st["iters"]) != MAX_ITERS:
        raise RuntimeError("Finish discovery before selection")
    ranked = sorted((c for c in st["cands"] if c != "c0"), key=lambda c: (-st["cands"][c]["mean"], int(c[1:])))[
        :3
    ]
    K = keys(S["select"], SELECT_REPS)
    check_budget(HARD_CAP)
    base = hb.run_batch(team, "hidden", ROUNDS, "", K, model=model)
    out = {"baseline": mean([d["acc"] for d in base.values()]), "results": {}, "finalist": None}
    for cid in ranked:
        check_budget(HARD_CAP)
        res = hb.run_batch(team, "hidden", ROUNDS, render(st["cands"][cid]["rules"]), K, model=model)
        g, lo, hi = paired(res, base)
        out["results"][cid] = {
            "search_mean": st["cands"][cid]["mean"],
            "select_mean": mean([d["acc"] for d in res.values()]),
            "gain": g,
            "ci": [lo, hi],
            "rules": st["cands"][cid]["rules"],
        }
        log(f"select {cid}: gain {g:+.3f} [{lo:+.3f}, {hi:+.3f}]", arm)
    pos = [c for c in out["results"] if out["results"][c]["gain"] > 0]
    if pos:
        out["finalist"] = max(pos, key=lambda c: (out["results"][c]["gain"], -int(c[1:])))
        (OUT / "finalist.md").write_text(render(out["results"][out["finalist"]]["rules"]))
    jsave(OUT / "selection.json", out)
    log(f"SELECT DONE finalist={out['finalist']}", arm)
