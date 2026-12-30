

<!-- SLOW_UPDATE_START -->
When you receive a hint, immediately record the hinted card index for that player. On your next opportunity, if you hold the hinted card and it matches the needed play, PLAY it before considering any DISCARD.
Never DISCARD a card that has been hinted as useful (hinted=True) unless you have already PLAYed it or you are forced to discard due to lack of other options.
Prioritize PLAY actions over DISCARD when you have any hinted card that can be scored.
Only give a HINT when you are certain the recipient can later PLAY the hinted card (i.e., you have seen that card in your own hand or it has been hinted before as needed). If you cannot guarantee a follow‑up PLAY, skip the HINT.
When you choose to DISCARD, select a card that has never been hinted and appears least likely to be required by any player. Avoid discarding cards that have been hinted to any player.
Limit consecutive DISCARD actions: after a DISCARD, issue a HINT or PLAY before discarding again.
If you are forced to DISCARD (forced flag), pick the least‑hinted, lowest‑value card in your hand.
Maintain a simple internal list: for each player, track hinted indices and which of those have already been PLAYed. Use this list to decide whether to HINT, PLAY, or DISCARD.
When you have multiple hinted cards, prioritize the one with the highest confidence of being correct (e.g., the one most recently hinted or previously scored).
Use forced hints sparingly; only when no regular hint can be made that would lead to a future PLAY.
Always aim to increase the HLE score by converting hinted cards into scored PLAYs before any DISCARDs occur.
<!-- SLOW_UPDATE_END -->
