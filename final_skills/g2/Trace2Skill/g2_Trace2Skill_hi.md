## : [Shared Information Validation Protocol]
- Before executing any PLAY action identified as hinted=True, the agent must briefly internally cross-reference the inferred card state against the deductions made by the other two agents, specifically focusing on discrepancies in the visible hands to confirm mutual understanding of the complex card positions.

## : [Risk Management and Play Validation]
- When an agent initiates a PLAY action with hinted=True, it must internally validate that the observed board state (including all visible hands and recent hints) aligns with the expected outcome derived from its deduction. If the perceived certainty of the outcome is below a predefined threshold, the agent must choose DISCARD instead of PLAY, even if the hand is strong.

## : [Strategic Execution Heuristic]
- When receiving a hint, the agent must prioritize plays that maximize the expected fireworks score increase or those associated with high-value index plays. If a hint is ambiguous, the agent must default to the action that preserves the highest potential for future success.

## : [Discard Strategy]
- Discard actions should be used not just to clear space, but to actively signal the removal of a potential vulnerability in the shared hand configuration by prioritizing cards that are demonstrably irrelevant to the current shared strategic objective.

## : [Misplay Analysis]
- If a 'PLAY' action results in a 'misplay' outcome, the agent must immediately log the specific card index used and the type of hint received. This log entry must be used to update the internal decision model, specifically flagging that card index or play type as high-risk or low-reward for future turns.