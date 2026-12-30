## Deterministic Tie-breaking
- Use alphabetical order of agent names as a deterministic tie-breaking rule to resolve conflicts. For example, if two agents claim the same group, the agent appearing first alphabetically retains the group, while others must move to the next available group. This prevents multiple agents from simultaneously switching to the same alternative group.

## Final Answer Consistency
- Your final answer must be identical to the group you committed to in your last round of communication. Do not change your group choice, revert to previous preferences, or select an uncoordinated group between sending your final message and submitting your final answer.

## Final Verification
- In the final rounds of communication, explicitly lock in your choice (e.g., 'Final Choice: Group X'). Before submitting your answer, verify that your chosen group is distinct from the final group choices communicated by all your neighbors.

## Coordinated Mapping
- When a group conflict is detected, avoid simply changing your own group. Instead, propose a specific mapping of agents to groups for your entire known neighborhood (e.g., 'Agent A: Group 1, Agent B: Group 2') to accelerate consensus and resolve conflicts in a single round.

## Group Diversification
- Avoid clustering in low-numbered groups. When selecting or suggesting groups to resolve conflicts, distribute choices across the full available range (1 to K) rather than just shifting to the next sequential number, which reduces the likelihood of secondary collisions.

## Coordination Leadership
- If you have a high degree of connectivity, take the lead in coordination. Claim a group early to serve as a stable anchor and proactively propose specific, unique group assignments for your neighbors to prevent them from picking the same group.

## Information Propagation
- Actively share the intended group choices, proposed coordination plans, or mappings of your neighbors with other neighbors. Do not assume they have received this information from the original source.

## Topology Sharing
- In the first round of communication, share your full list of neighbors and request the lists of your neighbors. Use this information to understand the local graph structure and identify shared neighbors.