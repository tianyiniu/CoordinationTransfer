"""One prompt with three search instances. No trajectory feedback or dev selection."""

import hashlib
import json
import random
import sys
from openai import OpenAI
from model_registry import ROOT
import mutations
import q9_reflector

ATTEMPTS = 3
MIN_WORDS = mutations.MIN_WORDS


def jload(p):
    return json.loads(p.read_text())


def jsave(p, obj):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    tmp.replace(p)


def hb_prompt():
    MAX_RULES, MAX_WORDS = mutations.LIMITS["hiddenbench"]
    sys.path.insert(0, str(ROOT / "scripts/hiddenbench"))
    import hb

    search = jload(ROOT / "data/hiddenbench.json")["search"]
    ids = random.Random(2026).sample(search, 3)
    blocks = []
    for j, i in enumerate(ids, 1):
        t = hb.BENCH[i]
        blocks.append(
            "\n".join(
                [
                    f"=== Task {j}",
                    f"Scenario: {t.description}",
                    f"Options: {', '.join(t.possible_answers)}; correct: {t.correct_answer}",
                    "Shared facts (seen by everyone):",
                    *[f"- {x}" for x in t.shared_information],
                    "Private facts (one per agent):",
                    *[f"- {x}" for x in t.hidden_information],
                ]
            )
        )
    # Setting paragraph and constraints copied from hb_pipeline.REFLECT; the rollouts are replaced by task text.
    prompt = f"""You are writing a short list of discussion rules that is added to the system prompt of every member of a group of LLM agents.

The setting: a group of 3 or 4 agents must choose one option. Everyone sees the same shared facts, and each agent also holds one private fact that only it can see. Each agent sees its facts as one shuffled list and is not told which of them is private. The shared facts point to a wrong option; the correct option only becomes clear when the private facts are pooled and weighed. The agents talk for 15 rounds (one or two sentences per turn, each agent sees the others' latest messages), then each votes. The score is the share of agents whose final vote is correct. Team: all agents are Qwen3.5-9B.

Below are 3 example tasks from this setting. You see only the task text; no discussions have been run.

{chr(10).join(blocks)}

Write the rules you expect would most improve the group's score. The rules must be general discussion behaviour that would apply to any such group decision: never mention scenario-specific names, places, options or facts. Each rule has at most {MAX_WORDS} words. There are at most {MAX_RULES} rules. Write each rule as plain sentences, without numbering or bullet points.

Return only JSON: {{"analysis": "<=80 words", "rules": ["<rule 1>", "..."]}}"""
    return prompt, ids


def an_prompt(task):
    MAX_RULES, MAX_WORDS = mutations.LIMITS["agentsnet"]
    import agentsnet_iterative as an
    import networkx as nx

    data = an.graphs()
    rng = random.Random(2026)
    keys = [
        rng.choice(sorted(k for k in data if k.startswith(f"search_{kind}_"))) for kind in ("ws", "ba", "dt")
    ]
    blocks = []
    for j, k in enumerate(keys, 1):
        g = nx.node_link_graph(data[k], edges="edges")
        lines = [f"=== Graph {j}"]
        for n in data[k]["nodes"]:
            lines.append(f"{n['name']} neighbors {[g.nodes[i]['name'] for i in g.neighbors(n['id'])]}")
        blocks.append("\n".join(lines))
    # Wording and constraints copied from agentsnet_iterative.Experiment.propose; the transcripts are replaced by graphs.
    deliveries = "five deliveries"
    prompt = f"""Write general coordination rules given to every Qwen3.5-9B agent on AgentsNet {task.replace("_", " ")}.
Agents can only message neighbors, synchronously, with {deliveries} before answering.
Success requires the entire graph to be solved.
Task: {an.OBJECTIVES[task]}
Below are 3 example graphs from this task. You see only the graphs; no episodes have been run.
{chr(10).join(blocks)}
Only propose coordination behavior. Do not change the output format or encode an instance-specific solution.
Write the rules you expect would most improve the success rate. Do not name specific agents or graphs.
Never write a personal name anywhere in a rule, including names that are also ordinary words (such as Mark,
Frank or Grace at the start of a sentence); refer to agents by their role instead. Rules with a name are rejected.
Each rule has at most {MAX_WORDS} words. There are at most {MAX_RULES} rules.
Write each rule as plain sentences, without numbering or bullet points. Return JSON with analysis (80 words max) and rules (a list of rule texts)."""
    return prompt, keys


def cb_prompt():
    MAX_RULES, MAX_WORDS = mutations.LIMITS["calbench"]
    rows = [json.loads(l) for l in (ROOT / "data/calbench/search.jsonl").read_text().splitlines() if l.strip()]
    tasks = random.Random(2026).sample(rows, 3)
    blocks = []
    for j, t in enumerate(tasks, 1):
        lines = [
            f"=== Task {j} ({t['difficulty']}, density {t['params']['density']})",
            "Calendars (16 slots; each agent sees only its own):",
        ]
        for a, cal in enumerate(t["calendars"]):
            cells = []
            for k, c in enumerate(cal):
                if c is None:
                    cells.append(f"{k}:free")
                else:
                    cells.append(
                        f"{k}:{'blocked' if c.get('blocked') else 'errand'}(cost {c['cost']})"
                        if "errand_id" in c
                        else f"{k}:{json.dumps(c)}"
                    )
            lines.append(f"agent {a}: " + ", ".join(cells))
        lines.append(
            "Meetings, one per round: "
            + "; ".join(f"meeting {m['id']} participants {m['participants']}" for m in t["meetings"])
        )
        lines.append(
            f"Oracle (lowest total cost) slots: {t['optimal']['assignments']}, total cost {t['optimal']['cost']}"
        )
        blocks.append("\n".join(lines))
    prompt = f"""You are writing a short list of coordination rules that is added to the system prompt of every member of a team of LLM agents. The system prompt already explains the game rules, the tools and some negotiation advice; your rules are appended after it.

The setting: 5 agents each manage one user's private calendar of 16 slots. Slots are free, hold an errand or an earlier meeting (movable, with a private rescheduling cost of 1, 10 or 100), or are blocked (cannot be used or moved). Five meetings arrive one per round, each with 3 participants. In each round the agents first talk (direct messages, a participant chat and an all-agent chat, up to 15 turns), then each participant places the meeting on its own calendar, moving items if needed. A round fails if participants choose different slots, use a blocked slot, or leave an earlier shared meeting inconsistent; a failed round also fails later rounds until repaired. Agents are told not to reveal their costs. The team is scored on scheduling every meeting and on the total rescheduling cost compared with an oracle. Team: all agents are Qwen3.5-9B.

Below are 3 example tasks from this setting. You see only the task text; no games have been run.

{chr(10).join(blocks)}

Write the rules you expect would most improve the team's results. The rules must be general coordination behaviour that would apply to any such task: never mention specific agents, slots, meetings or task details. Each rule has at most {MAX_WORDS} words. There are at most {MAX_RULES} rules. Write each rule as plain sentences, without numbering or bullet points.

Return only JSON: {{"analysis": "<=80 words", "rules": ["<rule 1>", "..."]}}"""
    return prompt, [t["seed"] for t in tasks]


def check(bench, rules):
    MAX_RULES, MAX_WORDS = mutations.LIMITS.get(bench, mutations.LIMITS["agentsnet"])
    if not isinstance(rules, list) or not rules or not all(isinstance(r, str) and r.strip() for r in rules):
        return "empty or malformed rule list"
    if len(rules) > MAX_RULES or any(len(r.split()) > MAX_WORDS for r in rules):
        return "too many rules or words"
    if any(len(r.split()) < MIN_WORDS for r in rules):
        return "rule too short"
    if bench in ("calbench", "hanabi"):
        return ""
    if bench == "hiddenbench":
        import hb_pipeline

        leak = hb_pipeline.answers_in(" ".join(rules))
        return f"mentions task options {leak[:3]}" if leak else ""
    import agentsnet_iterative as an

    found = an.names_in(an.render(rules))
    return f"contains names {found[:3]}" if found else ""


def hanabi_prompt():
    import game_rollouts as gr
    from game_search import SETTINGS

    runner, data = gr.load("hanabi")
    seeds = random.Random(2026).sample(list(data["search"]), 3)
    blocks = []
    for seed in seeds:
        obs = runner.make_env(3, int(seed)).reset()
        player = obs["current_player"]
        po = obs["player_observations"][player]
        moves = runner.order_moves(po["legal_moves"])
        view = runner.build_messages(po, moves, player, {"final_player": None}, "")
        blocks.append(view[0]["content"])
    count, words = mutations.LIMITS["hanabi"]
    setting = SETTINGS["hanabi"].split("\n")[0]
    prompt = f"""Write general coordination rules given to every Qwen3.5-9B player.
{setting}
Here are three opening player views. No moves have been played.
{chr(10).join(blocks)}
Write rules executable by each player from their own observations. Never encode a deal or change the move format.
Use at most {count} plain rules, each at most {words} words, without numbering or bullets.
Return only JSON: {{"analysis": "<=80 words", "rules": ["<rule 1>", "..."]}}"""
    return prompt, seeds


def prepare(task, folder, models, stage):
    builders = dict(hiddenbench=hb_prompt, calbench=cb_prompt, hanabi=hanabi_prompt)
    prompt, items = builders[task]() if task in builders else an_prompt(task)
    prompt = prompt.replace("Qwen3.5-9B", models["agent"].label)
    if stage == "check":
        print(f"{task} zero-shot prompt ready for {len(items)} search examples")
        return
    path = folder / "skill.json"
    identity = dict(
        task=task,
        items=items,
        reflector=models["reflector"].name,
        prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
    )
    if path.exists():
        saved = jload(path)
        if (
            any(saved.get(k) != v for k, v in identity.items())
            or check(task, saved["rules"])
            or saved["digest"] != digest(saved["rules"])
        ):
            raise ValueError(f"Inconsistent zero-shot skill in {path}")
        return saved
    if stage != "discover":
        raise RuntimeError("Write the zero-shot skill first")
    model = models["reflector"]
    client = (
        q9_reflector.client(model)
        if model.local
        else OpenAI(api_key=model.api_key(), base_url=model.url, timeout=600)
    )
    for attempt in range(ATTEMPTS):
        if model.local:
            response = q9_reflector.propose(client, prompt, model, operator="restart")
        else:
            response = client.chat.completions.create(
                model=model.name,
                messages=[dict(role="user", content=prompt)],
                response_format={"type": "json_object"},
            )
        raw = response.choices[0].message.content
        try:
            obj = json.loads(raw)
            rules = [mutations.plain(r) if isinstance(r, str) else r for r in obj["rules"]]
            error = check(task, rules) if isinstance(obj["rules"], list) else "expected a list"
        except (TypeError, KeyError, ValueError):
            error = "invalid output"
        jsave(
            folder / f"attempt_{attempt}.json",
            dict(
                prompt=prompt, raw=raw, error=error, usage=response.usage.model_dump() if response.usage else {}
            ),
        )
        if not error:
            result = dict(identity, rules=rules, finalist="zero-shot", digest=digest(rules))
            jsave(path, result)
            return result
    raise RuntimeError(f"No valid zero-shot skill after {ATTEMPTS} attempts")


def digest(rules):
    return hashlib.sha256(json.dumps(rules).encode()).hexdigest()
