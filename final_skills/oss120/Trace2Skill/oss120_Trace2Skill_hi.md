## Hint‑Token Usage Priority
- If a hint token is available, give a hint before discarding. Prioritise hints as follows: (1) Play hint – a singleton or leftmost hint that signals an immediately playable card (S3‑S4); (2) Discard hint – a singleton hint that marks a known dead card (S5); (3) Informational singleton hint – any hint that isolates a single card for future use; (4) If none of the above are possible, discard a safe card as per S6. Hint tokens are spent only on hints that provide new actionable information; redundant hints are avoided.

## Deterministic Target for Multi‑Card Hints (Leftmost Rule)
- Whenever a hint (numeric or colour) highlights more than one card, the intended actionable card is always the leftmost (lowest index) matching card in the recipient’s hand. The player interprets only that leftmost card as the target for play or discard; the other highlighted cards convey only background information.

## Safe Discard Selection When No Explicit Discard Hint
- When a player must discard and has not received a discard cue, they choose the leftmost card that has never been hinted and is provably safe: a duplicate of a rank already on the firework, a rank higher than the needed rank for its colour, or a card whose colour firework is already complete. If every card has been hinted, discard the leftmost hinted card that meets the same safety criteria. Never discard a hinted card that could become playable.

## Play Hint Interpretation – Numeric Hints
- A numeric hint N to a player asserts that at least one highlighted card has rank N and that N equals the current firework height of its colour plus one. The recipient must, on their next turn, play the leftmost highlighted card of rank N (by the Leftmost Rule). If no highlighted card satisfies N = firework + 1, the hint is informational only; no play is mandated.

## Play Hint Interpretation – Colour Hints
- A colour hint C to a player asserts that at least one highlighted card of colour C is the next required rank for that colour (firework height + 1). The recipient must play the leftmost highlighted card of colour C that satisfies this condition on their next turn. If no highlighted card meets the condition, the hint is informational only.

## Discard Hint Interpretation – Exhausted Numbers and Completed Colours
- A numeric hint N is a discard cue if all copies of rank N are already played or discarded (the rank is exhausted). A colour hint C is a discard cue if the firework of colour C is already at rank 5 (complete). Upon receiving such a hint, the player must discard the leftmost highlighted card matching the hint on their next turn.

## Singleton Hint Principle
- When giving a hint, prefer to isolate exactly one card in the recipient’s hand (a singleton hint). The hinted card is treated as the unique subject of the hint. If no singleton hint is possible, the hint must still be unambiguous (see Leftmost Rule).

## Avoid Repeating Identical Hints Before Resolution
- After giving a numeric or colour hint to a player, the giver must not repeat the same hint to the same player until the hinted card has been either played or discarded. This prevents wasteful hint cycles and conserves tokens.

## Optional Identity Construction via Rank‑1 Hints
- A rank‑1 hint may be used to assign a permanent identity to the highlighted card. Later, a colour hint that also includes that card reveals its full identity, allowing the player to play it as soon as its rank becomes the next needed number. This technique is optional and only employed when it does not interfere with higher‑priority play hints.

## Forced Hint Chain
- After a player acts on a hint (plays or discards as instructed), their next turn must be a hint (if a hint token is available). The new hint follows the priority order from the Hint‑Token Usage Priority rule (S7). This guarantees a continuous flow of actionable information and avoids forced discards when hints remain.

## Optional Rank‑Finesse (Advanced)
- If a player knows that the opposite neighbour holds a playable card of rank N (N = 1‑3) and that the left neighbour already knows they have a card of rank N, the giver may hint rank N to the left neighbour. The left neighbour does not act; the opposite neighbour infers they hold the playable card and will play it on their next turn. Use only when the inference is unambiguous.