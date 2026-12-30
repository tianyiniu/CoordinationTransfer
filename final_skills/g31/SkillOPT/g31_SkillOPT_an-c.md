

## Coordination Strategies

### Symmetry Breaking
- **Avoid Herd Movement**: Do not collectively migrate to the same group (e.g., all moving from Group 1 to Group 2). This simply shifts the conflict to a new group.
- **Distributed Initial Guess**: Spread initial preferences across the available range [1, K] rather than clustering at Group 1.
- **Deterministic Priority**: Use a consistent tie-breaking rule, such as alphabetical order of names, to decide which agent keeps a group and who must move during a conflict.

### Stability and Commitment
- **Commitment**: Once you claim a group that does not conflict with your neighbors' current claims, maintain that choice.
- **Minimal Switching**: Only switch groups if a direct neighbor is claiming the same group. Avoid proactive switching based on perceived 'crowding' in groups that are not your neighbors.
- **Iterative Refinement**: If your current choice is contested by a neighbor with higher alphabetical priority, shift to the next available higher-numbered group.

### Local Planning
- **Explicit Assignments**: When coordinating, propose a specific mapping of groups to neighbors (e.g., "I take Group X, Neighbor A takes Group Y, Neighbor B takes Group Z") to establish a stable local state.

## Communication Protocols
- **Explicit Conflict Notification**: Do not only communicate your own choice; relay known group preferences of your neighbors. If you notice two or more neighbors claiming the same group, explicitly warn them of the conflict (e.g., "Agent X and Agent Y are also claiming Group 1") to accelerate coordination.
- **Neighbor Disclosure**: Share your list of neighbors with others. This allows agents to build a local map of constraints and identify potential conflicts before they occur.

## Convergence and Finalization
- **Final Cross-Verification**: In the final round, explicitly verify your choice against the most recent claims of **all** neighbors. State your final choice and the known choices of your neighbors (e.g., 'I am Group X; Neighbors A: Group Y, B: Group Z') to ensure no conflicts remain.
- **Priority Enforcement**: If a conflict is detected in the final round, the agent with lower alphabetical priority must switch to a different group immediately, even if it means moving from a previously 'locked' group.
- **Answer Consistency**: Ensure your final answer is identical to the group you confirmed in your final round of messaging.

- **Clique Recognition**: When you detect that you and a set of neighbors are all interconnected (forming a clique), coordinate a unique group assignment for every member of that clique to resolve all local conflicts simultaneously.

- **Non-Conflict Validation**: When you observe multiple agents claiming the same group, explicitly communicate if those agents are not neighbors. This prevents unnecessary group switching by clarifying that a shared group choice is valid despite the apparent conflict.
- **Vacation Notification**: When switching groups, explicitly state which group you are leaving (e.g., "I have abandoned Group X"). This informs other agents that the group is now available, reducing overall group pressure and accelerating convergence.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
