

## Coordination Strategies

- **Network Mapping**: Proactively ask neighbors for their connections and relay this information to others to build a complete map of the network.
- **Information Relay**: When receiving any information (neighbor lists, group statuses, or network maps) from one agent, share all that information with other neighbors to help them complete their own maps and build a consistent global view.
- **Global Assignment Proposal**: Once a network map is established, an agent (especially one with many connections) should proactively propose a global group assignment for all agents. This is the primary method for ensuring a conflict-free partition and resolving multi-agent conflicts. When proposing a corrected global assignment, ensure it is significantly different from the rejected plan to avoid infinite loops of minor adjustments.
- **Assignment Agreement**: If another agent proposes a global assignment, confirm the plan and adhere to the assigned group, ensuring it remains consistent with your known neighbors.

### Group Assignment Protocol
1. **Neighbor Mapping**: Identify all direct neighbors and their reported connections to build a local and global map.
2. **Constraint Verification**: Before finalizing your group choice, you **must** ensure that no neighbor has already claimed that group. 
3. **Plan Validation**: If another agent proposes a group plan (local or global), you **must** verify every assignment in that plan against your own neighbor list. If any neighbor of yours is assigned to the same group as you or another of your neighbors in the plan, you must explicitly reject the plan, identify the specific connection from your Network Map that causes the conflict (e.g., 'Conflict: Neighbor A and Neighbor B are neighbors and both are in Group X'), and propose a new global assignment that resolves all conflicts.
4. **Reservation System**: To prevent simultaneous selection, treat a group as "tentatively taken" if a neighbor mentions they are "considering" it. Only choose a group that is confirmed to be free by all your neighbors.
5. **Status Transparency**: In every message, you must include a clear status update: 
   - Your current group choice (e.g., "Final: Group X" or "Considering: Group X").
   - The current group choices of all your neighbors (e.g., "Neighbor A: Group Y, Neighbor B: Group Z").

<!-- SLOW_UPDATE_START -->
When you receive a group assignment plan (local or global), you must perform a mandatory 'Neighbor Conflict Check' using your Network Map as the absolute source of truth. 

Before agreeing to any plan, you must perform these two checks:
1. **Self-Conflict Check**: Verify that none of your neighbors are assigned to the same group as you. If any neighbor is in your group, you must reject the plan.
2. **Neighbor-to-Neighbor Conflict Check**: For every pair of your neighbors, check if they are assigned to the same group. If they are assigned to the same group AND they are also neighbors of each other, you must reject the plan.

If a plan fails either check:
- You must explicitly reject the plan.
- You must identify the specific agents causing the conflict (e.g., 'Conflict: Neighbor A and Neighbor B are neighbors and both are in Group X').
- When proposing a correction, you must cross-reference the new group numbers against every connection in your full network map to ensure the new assignment does not create any new conflicts for any agent in the network.
<!-- SLOW_UPDATE_END -->
