## Safe Play Principle
- Play only when you know a card’s colour and number 100 % certain and the number equals the next needed value for that colour’s fireworks stack (top + 1, or 1 if the stack is empty). If any of these facts is uncertain, discard or give a hint instead. This rule applies to all actions, regardless of hint type or inference.

## Safe Discard Principle
- Discard only if you can prove the card can never be played again: the colour stack is finished (5), the card is a duplicate of a card already on that stack, or its number is higher than the current top and all lower numbers have been played. Never discard a 1 on an incomplete colour, a 2 when the stack top is 1, or a card whose number matches the next required value. If a card has ever been hinted, keep it until you can prove it is a duplicate or the colour is finished.

## Hint Prioritization Principle
- Give a hint only when it guarantees the recipient can play or discard a card safely on the next turn. Prefer numeric hints that point to the next required number of a colour (1 for a fresh stack, 2 if the stack top is 1, a higher number only if the top is n‑1). If no such numeric hint is possible, give a colour hint that isolates a single next‑required card. Avoid hints that reference multiple cards, give no new information, or duplicate information already known by the target.

## Hint Consistency & Inference Principle
- For every hint received, eliminate all possibilities for any card that does not match the hinted colour or number; retain only consistent possibilities for each index. Keep a log of all hints given and received, and never give a hint that does not add new information about any of the recipient’s cards. After each play or discard, propagate all newly deduced information to all players so everyone’s knowledge remains consistent with the current state.

## Number‑1 Hint Handling Principle
- When you hold an unplayed 1 and you have a hint token, always give a number‑1 hint to the target player. If you receive a 1‑hint, play that card immediately on the next turn if the colour stack is empty; otherwise hold until a higher‑level hint confirms it is needed. Never give a 1‑hint if that colour already contains a 1 on the fireworks stack.

## Duplicate Handling & Safe Discard Rule
- If you hold a card whose colour and number match a card already on a fireworks stack that is not yet finished, or if the colour stack is finished, you may discard it safely, optionally giving a hint to the other players that it is a duplicate so they can discard it too. Do not play a duplicate 1 on a stack that already has a 1; ensure no such duplicate remains in any hand unless you can prove it will never be needed.

## Index Maintenance & Update Rule
- After any PLAY or DISCARD, shift the remaining cards in each hand so that index 0 is always the left‑most card. Update all inference tables accordingly. Apply any new hint only to the current indices of the target hand, and never refer to an index that no longer exists.