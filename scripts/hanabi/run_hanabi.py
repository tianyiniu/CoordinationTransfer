from __future__ import annotations

import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "external/hanabi"))
from hanabi_learning_environment import rl_env, pyhanabi  # noqa: E402
from scaffolds import sherlock, order_moves  # noqa: E402
from agent import parse_details  # noqa: E402

MAX_ATTEMPTS = 3  # full replies per turn before the fallback move
Q9_MAX_TOKENS = 4096
SCAFFOLD = "sherlock"
Q9_THINK = False
FORCE = (
    "Stop reasoning now. Reply with exactly one line in this format and nothing else:\n"
    "Chosen Move Number: [number]"
)
LUNA_IN, LUNA_OUT = 0.10, 0.50  # dollars per million tokens


def luna_usd(usage):
    return sum(u["prompt_tokens"] * LUNA_IN + u["completion_tokens"] * LUNA_OUT for u in usage) / 1e6


def make_env(players, seed):
    return rl_env.HanabiEnv(
        config={
            "colors": 5,
            "ranks": 5,
            "players": players,
            "max_information_tokens": 8,
            "max_life_tokens": 3,
            "observation_type": pyhanabi.AgentObservationType.CARD_KNOWLEDGE.value,
            "seed": seed,
        }
    )


def build_messages(po, ordered, cur, context, skill):
    msgs = sherlock(po, ordered, cur, memory=context)
    if skill:
        msgs[0]["content"] += "\n\nTEAM RULES (every player has the same rules):\n" + skill.strip()
    return msgs


def fallback_index(ordered):
    """Never play blind on a format failure: first discard, else first hint."""
    for i, m in enumerate(ordered):
        if m["action_type"] != "PLAY":
            return i
    return 0


async def play_game(client, team, arm, open_hands, seed, players, skill, budget, out_dir, sem, *, endpoint):
    if open_hands:
        raise ValueError("Only hidden hands are supported")
    model = endpoint.name
    local = endpoint.local
    path = out_dir / f"{arm}_p{players}_s{seed}.json"
    if path.exists():
        return json.loads(path.read_text())
    async with sem:
        env = make_env(players, seed)
        obs = env.reset()
        log, usage = [], []
        final_player, done, turn = None, False, 0
        t0 = time.time()
        while not done and turn < 250:
            cur = obs["current_player"]
            po = obs["player_observations"][cur]
            if po["deck_size"] == 0 and final_player is None:
                final_player = (cur - 1) % players
            ordered = order_moves(po["legal_moves"])
            msgs = build_messages(po, ordered, cur, {"final_player": final_player}, skill)
            responses, idx = [], None
            last_reasoning = [""]

            async def call(messages, kind, cap, think=None):
                opts = {}
                if local:
                    think = Q9_THINK if think is None else think
                    opts = dict(max_tokens=cap, extra_body={"chat_template_kwargs": {"enable_thinking": think}})
                else:
                    budget.check()
                r = await client.chat.completions.create(model=model, messages=messages, **opts)
                u = r.usage
                if u is None or u.prompt_tokens is None or u.completion_tokens is None:
                    raise RuntimeError("missing usage")
                usage.append({"prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens})
                if not local:
                    budget.charge(luna_usd(usage[-1:]))
                text = r.choices[0].message.content or ""
                reasoning = getattr(r.choices[0].message, "reasoning_content", None) or ""
                last_reasoning[0] = reasoning
                responses.append(
                    {
                        "kind": kind,
                        "text": text,
                        "finish": r.choices[0].finish_reason,
                        "completion_tokens": u.completion_tokens,
                        "reasoning_chars": len(getattr(r.choices[0].message, "reasoning_content", None) or ""),
                    }
                )
                return text, parse_details(text, len(ordered), allow_numeric_fallback=False)["index"]

            for _ in range(MAX_ATTEMPTS):
                text, idx = await call(msgs, "main", Q9_MAX_TOKENS)
                if idx is not None:
                    break
                # Reply cut off or missing the answer line: ask for the move only.
                carried = (last_reasoning[0] + "\n" + text).strip() if last_reasoning[0] else text
                forced = msgs + [{"role": "assistant", "content": carried}, {"role": "user", "content": FORCE}]
                _, idx = await call(forced, "forced", 64, think=False)
                if idx is not None:
                    break
            fell_back = idx is None
            if fell_back:
                idx = fallback_index(ordered)
            move = ordered[idx]
            ck = po["card_knowledge"][0]
            hinted = None
            if move["action_type"] in ("PLAY", "DISCARD"):
                k = ck[move["card_index"]]
                hinted = k["color"] is not None or k["rank"] is not None
            lives_before = po["life_tokens"]
            fw_before = sum(po["fireworks"].values())
            obs, _, done, _ = env.step(move)
            post = obs["player_observations"][cur]
            log.append(
                {
                    "turn": turn,
                    "player": cur,
                    "move": move,
                    "n_legal": len(ordered),
                    "attempts": len(responses),
                    "fallback": fell_back,
                    "decided_by": "fallback" if fell_back else responses[-1]["kind"],
                    "card_hinted": hinted,
                    "misplay": post["life_tokens"] < lives_before,
                    "scored": sum(post["fireworks"].values()) > fw_before,
                    "responses": responses,
                }
            )
            turn += 1
            if turn % 10 == 0:
                (out_dir / f"{arm}_p{players}_s{seed}.partial").write_text(json.dumps(log))
                print(
                    f"  {arm} s{seed} turn {turn} score {sum(post['fireworks'].values())} "
                    f"lives {post['life_tokens']} {time.time() - t0:.0f}s",
                    flush=True,
                )
        fw = obs["player_observations"][0]["fireworks"]
        lives = obs["player_observations"][0]["life_tokens"]
        progress = sum(fw.values())
        res = {
            "arm": arm,
            "model": model,
            "open_hands": open_hands,
            "players": players,
            "scaffold": SCAFFOLD,
            "q9_think": Q9_THINK if local else None,
            "q9_max_tokens": Q9_MAX_TOKENS if local else None,
            "seed": seed,
            "skill": skill,
            "score_progress": progress,
            "score_hle": 0 if lives == 0 else progress,
            "lives_left": lives,
            "lost_on_lives": lives == 0,
            "turns": turn,
            "truncated": not done,
            "fireworks": fw,
            "wall_sec": round(time.time() - t0, 1),
            "usage": usage,
            "luna_usd": luna_usd(usage) if team == "luna" else 0.0,
            "log": log,
        }
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(res))
        tmp.replace(path)
        (out_dir / f"{arm}_p{players}_s{seed}.partial").unlink(missing_ok=True)
        print(
            f"{arm} s{seed}: progress={progress} hle={res['score_hle']} lives={lives} "
            f"turns={turn} {res['wall_sec']}s",
            flush=True,
        )
        return res
