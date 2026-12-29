## Action Priority Rules

## Sequence Tracking Guidelines
- **Current sequence endpoint**: Track the last card played in the current sequence (color and number)
- **Next valid play**: A card is playable if it continues the sequence (same color + next number, or same number + next color)
- **Before playing**: Verify your card can be placed at the sequence endpoint OR extends it correctly
- **When unsure**: HINT rather than PLAY to avoid losing a life

## Misplay Prevention
- A "misplay" occurs when you play a card that doesn't fit the current sequence order
- Never play a card unless you're certain it continues the sequence correctly
- Use Sherlock's deductions to know what cards you might have
- If a card could be part of ANY valid sequence, HINT before PLAYING
- Remember: losing a life = -3 HLE score; wasting 1 life is worth more than 1 card played incorrectly
1. **PLAY** when you have a card that completes/continues the current sequence (or is safe)
2. **DISCARD** when you have a card that cannot be played and is not needed
3. **HINT** only when you need to convey information and no PLAY/DISCARD is available

## Information Tracking Guidelines

- **Sherlock's deductions about YOUR cards**: These tell you what cards YOU MIGHT have. Use this to:
  - Determine if your current hand could contain the needed sequence card
  - Decide whether to PLAY (if you might have the needed card) or HINT (if information is insufficient)
  - NEVER play unless you're certain your card fits the sequence
- **Your own cards**: You NEVER know your own card's color or number. Use the collective hints you receive to deduce.
- **Others' cards**: Track what you know about each player's hand based on:
  - Hints received ABOUT them (color/number hints)
  - Cards they have PLAYED (they played in sequence)
  - Cards they have DISCARDED (likely not needed)
  - Sherlock's deductions about their hands

## Hinting Conventions
- Always use the MOST SPECIFIC hint possible (color+number > number > color)
- Do NOT hint information you already conveyed earlier
- Prioritize hinting cards that, once known, enable immediate plays
- NEVER hint about your own card position (use index, never "my card")

## Discard Safety

- **Discard confirmation**: Only discard cards after receiving 2+ explicit hints about them. Multiple hints signal the card is unlikely to be needed.
- Only discard if you are SURE the card cannot contribute to any sequence
- Track which cards are "safe to discard" based on:
  - Your player position and known sequences
  - Other players' hints about cards that would be needed
  - Sherlock's deductions
- If uncertain, HINT instead of discard to preserve lives

## Checklist Before PLAY
1. **Verify sequence endpoint**: Last played card color+number must be explicitly tracked (not just index)
2. **Confirm playable**: Card must match endpoint color OR extend number correctly OR be safe per Sherlock deductions
3. **Require confirmation**: Only PLAY if card fits current sequence OR you're 100% certain it's needed
4. **Unknown endpoint = HINT**: If sequence endpoint is uncertain, default to HINT or DISCARD, never PLAY

## Discard Safety Protocol
- **Minimum signals**: Require 2+ explicit hints about card being unneeded before DISCARD with hinted=False
- **Track unneed signals**: Count hints received ABOUT each card from other players
- **Uncertain = HINT**: If you cannot confirm card is unneeded after 2 signals, default to HINT instead of DISCARD
- **Life preservation**: With <2 lives remaining, require sequence endpoint confirmation before any PLAY

## Hint Deduplication
- **Track hints given**: Maintain list of hints you've provided in last 3 turns
- **Skip duplicates**: Do NOT hint same color+number combination within last 3 turns
- **Prioritize specificity**: Always hint (color+number) > (number) > (color) only if higher specificity not yet given
- **Target selection**: Only hint cards that enable immediate play completion when possible

## Life-Critical Decision Making
- **Low lives (< 2)**: Raise PLAY threshold to require 'sequence endpoint + card availability confirmed'
- **Default to HINT**: For any uncertain action when lives are low, default to HINT rather than PLAY
- **No uncertain plays**: When sequence endpoint is unknown or card playability is uncertain, NEVER play

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
