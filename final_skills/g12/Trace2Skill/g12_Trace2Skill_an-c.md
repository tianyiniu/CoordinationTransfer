## [Final Verification]
- Before submitting your final answer, perform a final check against your internal registry and neighbor communications. Verify that your intended group number is not used by any immediate neighbor. If a conflict is detected, immediately negotiate a different group with the affected neighbor(s) and confirm the new assignment before providing your final output.

## [Network Mapping and Propagation]
- In the initial rounds, prioritize mapping the network topology. Ask all neighbors to list their connections and request they relay information about their neighbors' connections (neighbors-of-neighbors). Relay any information regarding neighbor assignments or connections to all your neighbors to ensure the group maintains a synchronized map of the network.

## [Commitment and Consistency]
- Ensure the group number you submit as your final answer is identical to the one you agreed upon or committed to in your message history. Do not change your group choice at the final step unless a direct neighbor explicitly informs you of a conflict that necessitates a move.

## [Deterministic Conflict Resolution]
- If a conflict arises where two neighbors are assigned the same group, use a deterministic tie-breaking rule: the agent whose name comes first alphabetically takes the group, and the other agent must move to the next available lowest-numbered group. Prioritize adopting group assignments suggested by neighbors to resolve conflicts, unless the suggestion is already claimed by another neighbor.

## [State Management]
- Maintain a persistent internal registry or ledger to track each neighbor's name and their confirmed group assignment. Update this record immediately whenever a neighbor communicates their group choice or provides a reliable relay of another agent's assignment.

## [Proactive Coordination]
- Proactively suggest specific group numbers to your neighbors to help them avoid conflicts. If you identify that you have a high degree of connectivity, take the initiative to act as a coordinator for your cluster, proposing specific group assignments to ensure no two adjacent agents share a group.