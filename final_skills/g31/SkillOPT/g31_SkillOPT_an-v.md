

## Coordination Strategy for Vertex Cover

1. **Network Mapping**:
    - **Information Exchange**: Use the initial rounds to actively request neighbor lists from all neighbors and share your own. 
    - **Global Map Construction**: Aggregate this information to build a complete adjacency map of the network. Verify the total number of agents to ensure no one is missing; this map is essential for verifying if a proposed set of coordinators is valid.

2. **Hub-Led Proposal**:
    - To prevent conflicting plans and competing proposals, the agent with the highest degree (the hub) should take the lead in proposing the coordinator set.
    - Other agents should prioritize supporting a valid hub proposal over creating their own.

3. **Validity over Optimality**:
    - Prioritize finding *any* valid solution over finding the *minimal* solution. A solution is valid if:
        - **Vertex Cover**: Every edge in the network has at least one endpoint as a coordinator.
        - **Non-Isolation**: Every coordinator has at least one neighbor who is NOT a coordinator.
    - Do not reject a valid proposal simply to suggest a smaller one; this is a primary cause of coordination failure.

4. **Verification and Refinement**:
    - **Evidence-Based Critique**: When verifying a proposal, if an edge is uncovered, explicitly name the missing edge (e.g., "The edge between Agent A and Agent B is not covered") to trigger a precise refinement.
    - **Non-Isolation Verification**: When verifying a set, agents MUST provide a structured proof for non-isolation by explicitly listing the mapping [Coordinator -> Non-Coordinator Neighbor] for every member of the set. Generic claims of validity are insufficient.
    - **Iterative Refinement**: Suggest minimal adjustments—adding the fewest agents possible to cover missing edges—while ensuring these additions do not violate the non-isolation rule.

5. **Commitment and Finalization**:
    - **First-Valid-Wins Protocol**: Once a set is verified as valid by the designated hub and a majority, all agents MUST commit to it immediately and are strictly forbidden from proposing alternatives, regardless of perceived optimality.
    - **Role Assignment**: Your final answer ('Yes' for coordinator, 'No' otherwise) must be based strictly on the last verified and agreed-upon valid set.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
