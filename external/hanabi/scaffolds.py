from __future__ import annotations

COLORS = "RYGWB"
COLOR_WORD = {"R": "Red", "Y": "Yellow", "G": "Green", "W": "White", "B": "Blue"}
COLOR_LOWER = {"R": "red", "Y": "yellow", "G": "green", "W": "white", "B": "blue"}

SHERLOCK_PREAMBLE = """You are a master of hanabi game. You are playing a game of Hanabi with {n} players. Hanabi is a cooperative card game where players work together to create a series of fireworks by playing cards in ascending numerical order starting from 1. Each player holds their cards facing outward so that all players can see everyone else's cards but not their own. The objective is to play cards in sequence (1 through 5) for each color without making mistakes. There are 5 different colors and each color has cards numbered 1 to 5.

Key Rules:

On your turn, you have three types of possible actions:

Give a Hint(Reveal): Provide a hint to another player about their cards, specifying either a color or a number present in their hand. Hints must be accurate and can only reveal positions of cards matching the hint.
Discard a Card: Discard one of your own cards to potentially gain an Info token.
Play a Card: Attempt to play a card from your hand. If played correctly in sequence, it adds to the fireworks; if not, it reduces one life token.

Tokens:
Life Tokens: Deducted when a wrong card is played.
Info Tokens: Used to give clues.
Illegal Moves: Playing a card that cannot be placed properly costs a life token. If life tokens reach zero, the game ends in failure.
Game End: The game ends when all fireworks are completed (perfect score of 25), or when the deck is exhausted and each player has taken one final turn, or when the players run out of life tokens.

State Representation: The game state is represented with the following details:

Life tokens: Number of remaining life tokens.
Info tokens: Number of available information tokens.
Fireworks: Current progress on each firework color (e.g., R1, Y0, G1, W0, B0).
Discards: Cards that have been discarded.

Your Role:

You are one of the players, cooperating with others to maximize the total score of the fireworks (the number of cards correctly played in sequence).
Although you cannot see your own cards, you can see the cards in the hands of your teammates.
Use hints, discards, and plays strategically to guide the team towards successful sequences.

Remember, communication is limited to hints about colors or numbers only, and sharing illegal or extraneous information is not allowed. Work together, follow the rules, and aim for the highest cooperative score possible!

Below is the current detailed state information.
"""

SHERLOCK_THINK = """
Please think step by step based on the current state
# Think step by step

## Evaluate Playable Cards in Hand

Look at each card in your hand.
Cross-reference with the current game state to see if any card can be immediately played to complete or extend a firework stack.
Consider hints you have received about each card (color/rank information) to determine if it might be safe to play.
If a card can be played without risk, prioritize playing it to score a point.

## Consider Teammates' Hands and Hint Opportunities

Analyze the visible cards in your teammates' hands.
Identify if any of their cards can now be played based on the current firework stacks or previous hints.
If you notice a teammate holds a card that can be played but they may not realize it, think about what hints you could give them.
Use hints to communicate critical information, such as color or rank, to help them make the right play.
Choose the hint that maximizes the chance for a correct play while considering the limited hint tokens.

## Assess Discard Options to Gain Info Tokens

Look for cards in your hand that are least likely to be playable or helpful in the near future.
Consider the remaining deck composition and cards already played/discarded to predict the value of each card.
Discard a card that you believe to be least useful to gain an Info token, especially if no immediate playable or hint options are available.
Ensure that discarding this card won't permanently remove a critical card needed to complete any firework stack.
"""

OUTPUT_SPEC = """
Output Format:
Reasoning: [Your reasoning justifying your choice based on the game state and strategic priorities]
Move Ratings: [Rate each legal move from -1 (terrible) to 1 (excellent), like "Move 0: 0.5, Move 1: -0.3, Move 2: 1.0, ..."]
Chosen Move Number: [number]"""


# ---------------------------------------------------------------- move ordering
def _move_sort_key(m: dict):
    """Canonical order from the Appendix J.1 example: Discards, Plays, Reveal-colour,
    Reveal-rank."""
    t = m["action_type"]
    if t == "DISCARD":
        return (0, m["card_index"], "")
    if t == "PLAY":
        return (1, m["card_index"], "")
    if t == "REVEAL_COLOR":
        return (2, m["target_offset"], m["color"])
    if t == "REVEAL_RANK":
        return (3, m["target_offset"], m["rank"])
    return (4, 0, "")


def order_moves(legal: list[dict]) -> list[dict]:
    return sorted(legal, key=_move_sort_key)


def describe_move(m: dict) -> str:
    t = m["action_type"]
    if t == "DISCARD":
        return f"(Discard {m['card_index']})"
    if t == "PLAY":
        return f"(Play {m['card_index']})"
    if t == "REVEAL_COLOR":
        return f"(Reveal player +{m['target_offset']} color {m['color']})"
    if t == "REVEAL_RANK":
        return f"(Reveal player +{m['target_offset']} rank {m['rank'] + 1})"
    return str(m)


def legal_moves_block(ordered: list[dict]) -> str:
    return "\n".join(f" {i}. {describe_move(m)}" for i, m in enumerate(ordered))


# ---------------------------------------------------------------- state pieces
def card_str(c: dict) -> str:
    """'Blue 3' style, used in Watson's Visible Hands."""
    return f"{COLOR_WORD[c['color']]} {c['rank'] + 1}"


def card_short(c: dict) -> str:
    """'W1' style, used in Sherlock's teammate descriptions."""
    return f"{c['color']}{c['rank'] + 1}"


def fireworks_str(fw: dict) -> str:
    return " ".join(f"{c}{fw[c]}" for c in COLORS)


def discards_str(discard_pile: list[dict]) -> str:
    if not discard_pile:
        return "none"
    counts: dict[tuple[str, int], int] = {}
    for c in discard_pile:
        counts[(c["color"], c["rank"] + 1)] = counts.get((c["color"], c["rank"] + 1), 0) + 1
    parts = []
    for col in COLORS:
        for rk in range(1, 6):
            n = counts.get((col, rk), 0)
            if n:
                noun = "card" if n == 1 else "cards"
                parts.append(f"{n} {COLOR_LOWER[col]} {noun} rank {rk}")
    return ", ".join(parts)


def hint_knowledge_str(ck_entry: dict) -> str:
    """Watson's 'Your Knowledge (Hints)' entry: revealed colour/rank only."""
    col = ck_entry.get("color")
    rank = ck_entry.get("rank")
    c = COLOR_WORD[col] if col else "UnknownColor"
    r = str(rank + 1) if rank is not None else "UnknownRank"
    return f"{c} {r}"


def plausible(pyh, hand_idx: int, pos: int) -> tuple[list[str], list[int]]:
    ck = pyh.card_knowledge()[hand_idx][pos]
    cols = [COLOR_WORD[COLORS[i]] for i in range(5) if ck.color_plausible(i)]
    ranks = [i + 1 for i in range(5) if ck.rank_plausible(i)]
    return cols, ranks


# ---------------------------------------------------------------- scaffolds
def sherlock(po: dict, ordered: list[dict], abs_player: int, memory=None) -> list[dict]:
    """Single long user message, per Appendix J.2. The engine supplies the belief state."""
    n = po["num_players"]
    pyh = po["pyhanabi"]
    fw = po["fireworks"]

    own_lines = []
    for pos in range(len(po["card_knowledge"][0])):
        k = po["card_knowledge"][0][pos]
        cols, ranks = plausible(pyh, 0, pos)
        col_c = k.get("color")
        rank_c = k.get("rank")
        known = f"{col_c if col_c else 'X'}{rank_c + 1 if rank_c is not None else 'X'}"
        if col_c is None and rank_c is None:
            desc = "No hints about this card's color or rank have been given yet."
        else:
            bits = []
            if col_c:
                bits.append(f"color is {COLOR_LOWER[col_c]}")
            if rank_c is not None:
                bits.append(f"rank is {rank_c + 1}")
            desc = "Known: " + " and ".join(bits) + "."
        own_lines.append(
            f"Card {pos}:\n- Known info: '{known}'. {desc}\n"
            f"- Could be any of these colors: {', '.join(cols)} with ranks: "
            f"{', '.join(str(r) for r in ranks)}."
        )

    other_lines = []
    for off in range(1, n):
        other_lines.append(f"Player +{off}'s hand:")
        for pos, c in enumerate(po["observed_hands"][off]):
            cols, ranks = plausible(pyh, off, pos)
            other_lines.append(
                f"- A card: You can see the card: '{card_short(c)}', "
                f"This player knows it could be any of these colors: {', '.join(cols)} "
                f"with ranks: {', '.join(str(r) for r in ranks)}."
            )

    state = (
        f"\nGame State:\n"
        f"There are {po['life_tokens']} life tokens and {po['information_tokens']} info tokens remaining.\n"
        f"The fireworks progress: " + ", ".join(f"{c} stack is at {fw[c]}" for c in COLORS) + ".\n"
        f"Your hand contains the following cards:\n" + "\n".join(own_lines) + "\n"
        f"From your perspective, you can see the other players' hands clearly. Here's what you observe:\n"
        + "\n".join(other_lines) + "\n"
        f"There are {po['deck_size']} cards remaining in the deck. "
        f"The discard pile contains: {discards_str(po['discard_pile'])}.\n"
    )
    user = (SHERLOCK_PREAMBLE.format(n=n) + state + _final_round_notice(memory) + SHERLOCK_THINK
            + f"\nLegal Moves:\n{legal_moves_block(ordered)}\n{OUTPUT_SPEC}")
    return [{"role": "user", "content": user}]


def _final_round_notice(context: dict | None) -> str:
    if not context or context.get("final_player") is None:
        return ""
    last = context["final_player"]
    return (
        "FINAL ROUND: The deck is empty. "
        f"Player {last} is the last player who will act before the game ends.\n"
    )
