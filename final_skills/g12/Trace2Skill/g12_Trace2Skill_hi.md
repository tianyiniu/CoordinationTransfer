## [Play Validation]
- Only execute a 'hinted=True' PLAY action if you have received a hint explicitly directed to your ID that uniquely identifies the card's property. Before playing, verify that the card at the target index exists in your hand and matches the hint. If a hint is ambiguous or if you have received no direct hint for the card in the current turn's observation, do not play. Do not guess which card a vague hint refers to.

## [Strategic Discards and Noise Reduction]
- Discard cards that are clearly not part of the current scoring sequence or are 'junk' cards to simplify the hand and reduce 'noise' for teammates. Use 'hinted=False' for discards that are not intended to communicate a specific property but are intended to remove a card from the game. If a card was previously hinted but cannot be played, prioritize keeping it unless it is confirmed useless.

## [Hand State and Index Management]
- Maintain a persistent internal record of your hand's card indices. Immediately after any 'PLAY' or 'DISCARD' action (by yourself or others), update this record: if a card at index $i$ is removed, decrement the indices of all cards at positions $j > i$ by 1. Never attempt to play or hint a card using an index that no longer exists in your current hand.

## [Hinting Conventions and Protocols]
- Strictly distinguish between a card's value (color or number) and its position (index). When providing hints, aim for uniqueness by providing both a color (use R, B, G, Y, W) and a number/index. If a hint could satisfy multiple cards in the target's hand, provide an additional attribute to ensure the hint is unambiguous. Never assume a number hint refers to an index unless it is explicitly specified as such.

## [Executor Coordination]
- Identify the 'Executor' as the player who has received the most hints recently. Dedicate your hints to the Executor to coordinate plays. If you are the Executor, prioritize playing cards that match the hints you have received.