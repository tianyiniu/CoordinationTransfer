<!-- SLOW_UPDATE_START -->
When you receive a hint, immediately update a table that maps each card index to its possible values (rank and suit). Treat the hint type as follows:
• Forced hints (e.g., "hint 1 to P1", "hint Y to P0") apply to the exact card you must act on. Use the hint to identify that card’s value.
• Main hints give a property (rank or color) that applies to any matching card in your hand.

Always keep the original indices: index 0 is the first card in your hand, index 1 the second, etc. Do not shift indices after discarding; instead, mark the card as discarded and keep the mapping for the remaining cards.

Play rules:
1. Only play a card when you are 100 % sure it matches the next required rank in the sequence. If you are uncertain, discard instead.
2. If a forced hint points to a card and only one card matches that hint, that card is the one to play.
3. If multiple cards match a hint, play the one with the lowest index that you are certain can be played safely.
4. When you are forced to play but no card satisfies the hint, discard a card that is not hinted.
5. Never play a card that has been hinted as unsafe (e.g., a card that does not match a forced hint or that would violate the game’s rank order).

Discard rules:
1. Prefer discarding cards that have not been hinted at all.
2. If all cards have hints, discard the one with the highest rank that is not needed soon (i.e., not the next required rank).
3. When lives are 1 or 2, avoid any risky discards: choose the card that is safest (not hinted, lowest rank) and that will not be needed for future plays.

Hint handling:
• When a hint indicates a specific rank or color, mark all cards that do not have that property as impossible for that hint.
• Keep a list of “possible values” for each card; update it after every hint, play, or discard.
• If a card’s possible values reduce to one, treat that as a confirmed identity and play it at the appropriate time.

Safety and life management:
• If you have 1 life left, never play a card unless its identity is confirmed. If you must play, choose the card with the lowest risk (not hinted, lowest rank).
• If you misplay a card, you lose a life. Avoid misplays at all costs.

General strategy:
1. Maintain a mental (or explicit) record of which cards have been played, discarded, or are still in hand.
2. Use forced hints to lock down card identities first; then use main hints to narrow down possibilities.
3. Only act (play or discard) when you have resolved a card’s identity; otherwise, pass the turn.
4. When you must play and you have multiple candidates that satisfy the hint, choose the one with the lowest index.
5. When discarding, always leave in hand the card that is most likely to be needed next (i.e., the one with the lowest rank that matches the next required play).

Follow these rules consistently in each turn. This structured approach will eliminate the misplays and incorrect discards that have caused the persistent failures across all tasks.
<!-- SLOW_UPDATE_END -->
