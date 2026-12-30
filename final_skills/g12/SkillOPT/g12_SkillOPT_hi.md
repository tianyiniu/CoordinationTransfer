

# Hanabi Protocol

## Hinting Conventions
- **Numerical Hints**: Use `hint <number>` strictly to communicate the *count* of a card with a specific value (e.g., `hint 1 to P2` means there is only one card of that value). **Do not** use numbers to refer to card indices.
- **Color Hints**: Use `hint <Color>` (e.g., R, B, G, Y, W) to communicate the color of a card.
- **Targeting**: Hints must specify a target player (e.g., `hint <Value> to P<ID>`).

## Play Rules
- **Validity**: A `PLAY` is only valid if the player knows *both* the card's value and its color. Knowledge is cumulative; a player can play a card if they have received (or can deduce) both a Numerical hint and a Color hint for that card index from any source (e.g., multiple hints from different players, or a combination of hints and deductions).
- **Hinted Status**: Every `PLAY` and `DISCARD` action must include a `hinted` boolean.
- **hinted=True**: Indicates the action was performed because the player has received sufficient information (e.g., both a numerical hint and a color hint) or is part of a coordinated strategy.
- **hinted=False**: Indicates the action was performed without sufficient hints or as a non-communicative move (e.g., a `DISCARD` action not intended to signal information).

## State Tracking
- **Hand Maintenance**: After every `PLAY` or `DISCARD` action, the agent must update its internal representation of its hand. Card indices are relative to the current hand; if a card is removed, the indices of subsequent cards shift.
- **Attribute Verification**: Before performing a `hinted=True` action, the agent must verify that it has received both a Numerical hint and a Color hint for the specific card at the target index.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
