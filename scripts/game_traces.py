import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAL_FILES = {
    split: f"data/calbench/{name}.jsonl"
    for split, name in [("train", "search"), ("val", "select"), ("test", "test")]
}
HANABI = dict(players=3, scaffold="sherlock", q9_think=False, q9_max_tokens=4096)


def calendar_tasks():
    tasks, seeds, scenarios = {}, set(), set()
    for split, filename in CAL_FILES.items():
        rows, names = {}, set()
        for line in (ROOT / filename).read_text().splitlines():
            if not line.strip():
                continue
            task = json.loads(line)
            seed, name = task["seed"], task["task_id"]
            scenario = json.dumps([task["calendars"], task["meetings"]], sort_keys=True)
            if seed in seeds or name in names or scenario in scenarios:
                raise ValueError(f"Duplicate calendar task in {filename}: {name}, seed {seed}")
            if len(task["calendars"]) != 5 or len(task["meetings"]) != 5:
                raise ValueError(f"Unexpected CalBench setup for {name}")
            names.add(name)
            seeds.add(seed)
            scenarios.add(scenario)
            rows[seed] = task
        tasks[split] = rows
    return tasks


# Characters of each message or conflict note the reflector sees (was 240 until 2026-12-23).
REFLECTOR_MSG_CHARS = 1000


def clip(text, cap=REFLECTOR_MSG_CHARS):
    text = str(text)
    return text if len(text) <= cap else text[:cap] + " [cut]"


def calendar_trace(game):
    m = game["metrics"]
    lines = [
        f"Scheduled {m['meetings_scheduled']}/5. Rescheduling cost {m['realized_cost']}. "
        f"Excess cost on scheduled meetings {m['scheduled_only_excess_cost']}."
    ]
    for event in game["events"]:
        kind, d = event["type"], event["data"]
        if kind == "round_start":
            lines.append(f"Round {d['round']} participants {d['meeting']['participants']}")
        elif kind in ("dm_sent", "participant_groupchat_sent", "groupchat_sent", "all_groupchat_sent"):
            lines.append(
                f"{kind} from {d.get('from_agent')} to {d.get('to_agents', d.get('to_agent'))} "
                f"{clip(d.get('content', ''))}"
            )
        elif kind == "batch_rejected":
            lines.append(f"Rejected agent {d['agent_id']} action. {clip(d['conflict_description'])}")
        elif kind == "resolution":
            lines.append(
                f"Slots {d['per_agent_slot']}, coordinated {d['coordinated']}, "
                f"inconsistent meetings {d['consistency_violated_meeting_ids']}"
            )
    return "\n".join(lines)


def hanabi_trace(game):
    lines = [
        f"HLE score {game['score_hle']}/25, progress {game['score_progress']}/25, "
        f"lives left {game['lives_left']}. Card indices start at zero."
    ]
    for turn in game["log"]:
        player, move = turn["player"], turn["move"]
        if "target_offset" in move:
            target = (player + move["target_offset"]) % game["players"]
            hint = move["color"] if "color" in move else move["rank"] + 1
            action = f"hint {hint} to P{target}"
        else:
            action = f"{move['action_type']} index {move['card_index']}, hinted={turn['card_hinted']}"
        outcome = "misplay" if turn["misplay"] else "scored" if turn["scored"] else ""
        lines.append(f"{turn['turn']} P{player} {action} {outcome} ({turn['decided_by']})")
    return "\n".join(lines)
