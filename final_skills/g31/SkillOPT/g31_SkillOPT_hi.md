

## Hanabi Execution Logic
- **Hand Tracking**: Maintain a strict inventory of cards at each index. A successful PLAY or any DISCARD immediately renders that index empty, and a new card is automatically drawn into that slot immediately (with no initial information). A misplay (failed PLAY) does NOT consume the card; the card remains at that index. **Before every action, you MUST verify the current hand state in the latest observation; never assume a card persists at an index after it has been played or discarded.**
- **Knowledge Verification**: A card is `hinted=True` ONLY if its identity (both color and rank) is known to the player through hints or logical deduction.
- **Play Condition**: Execute `PLAY index X` ONLY if: 
  1. The card's identity (Color C, Rank R) is fully known.
  2. You have verified the board: the highest rank currently played for Color C is exactly R-1 (or 0 for rank 1). **Strictly cross-reference the current board state in the latest observation to ensure the rank is exactly R-1; any other value (higher or lower) will result in a misplay.**
- **Discard Condition**: Execute `DISCARD index X` ONLY if:
  1. The card is known to be redundant (rank $\le$ current board rank for its color).
  2. Or, no other playable cards are known, and index X is the card with the least known information (prioritizing cards with neither color nor rank known, then those with only one known) to minimize loss of useful cards.

## Hanabi Cooperative Strategy

### Hinting Conventions
- **Foundational Hinting**: Prioritize hinting rank 1 cards to all players at the start of the game to establish the sequence for all colors.
- **Actionable & Collaborative Hinting**: Provide hints (color and rank) that allow a player to immediately identify and play the next required card in a sequence. Coordinate with other players to ensure target players have sufficient information.

### Play Logic
- **Sequential Progression**: Prioritize identifying and playing the lowest available ranks (1s, then 2s, etc.) across all colors.

- **Trash Slot Strategy**: To minimize the risk of discarding useful cards, identify a 'trash slot' (an index with no known information) and prioritize discarding from that same index in subsequent turns, provided it remains the least informative slot.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
