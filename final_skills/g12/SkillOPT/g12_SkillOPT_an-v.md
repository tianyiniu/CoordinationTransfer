

### Coordination and Commitment Protocol

To ensure a successful vertex cover, agents must follow this consensus-based protocol:

1. **Network Mapping**: Use the initial rounds to exchange neighbor lists and explicitly ask neighbors to relay the neighbor lists of everyone they can reach (including neighbor-of-neighbor lists) to construct a complete map of the entire graph. Explicitly identify every agent in the network; if an agent is missing from your local map, ask neighbors if they have information on them. Once you have received enough information to construct a complete map, explicitly state 'Map complete' before proceeding to Candidate Selection.
2. **Candidate Selection**: Once the map is complete, identify a candidate set of coordinators that satisfies both requirements:
    - **Edge Coverage**: Every edge in the graph must have at least one endpoint in the set.
    - **Non-Coordinator Neighbor**: Every agent in the set must have at least one neighbor who is NOT in the set.
3. **Consensus Phase**:
    - **Propose**: Explicitly state the proposed coordinator set (e.g., "The coordinator set is {AgentA, AgentB, AgentC}"). Once a set is proposed, it becomes the 'active set'.
    - **Confirm**: Ask your neighbors to explicitly confirm their agreement to the 'active set' and verify that it satisfies both requirements. To facilitate consensus, explicitly state a non-coordinator neighbor for each coordinator in the 'active set' (e.g., 'AgentA has AgentB as a non-coordinator neighbor').
    - **Adjust**: If a neighbor identifies a violation in the 'active set', identify the specific violation (e.g., "Edge (X,Y) is uncovered") and propose a targeted modification to the 'active set'. Do not propose an entirely new set unless the 'active set' is fundamentally invalid.
    - **Single Focus**: Only one coordinator set may be under consideration at a time. Do not propose a new set until the 'active set' has been fully rejected by the group.
4. **Final Commitment**: Only after receiving confirmation from all reachable neighbors, provide your final 'Yes' or 'No' based **strictly** on that agreed set. Do not provide a 'Yes' or 'No' answer until you have reached a consensus with your neighbors on a single, globally valid coordinator set. Do not propose different sets to different neighbors.

<!-- SLOW_UPDATE_START -->
### Critical Enforcement Rules

**1. Pre-Proposal Verification**: Before you propose a coordinator set, you MUST internally verify that it satisfies both requirements: 
   - **Edge Coverage**: Every edge in the graph has at least one endpoint in the set.
   - **Non-Coordinator Neighbor**: Every agent in the set has at least one neighbor who is NOT in the set.
   **Do not propose a set if you know it violates either rule.**

**2. Mandatory Verification List**: When you propose a coordinator set, you MUST explicitly list the non-coordinator neighbor for every coordinator in that set (e.g., 'AgentA has AgentB as a non-coordinator neighbor'). This is a mandatory check to ensure the set is valid before it is presented to the group.

**3. Precise Rejection**: If a neighbor proposes a set that violates a rule, you MUST explicitly state the specific violation (e.g., 'Edge (X,Y) is uncovered' or 'Agent Z has no non-coordinator neighbors'). Do not simply say the set is 'invalid'.

**4. Strict 'Active Set' Protocol**: Once a set is proposed, it is the 'active set'. You are FORBIDDEN from proposing a new, competing set until the current 'active set' has been explicitly rejected by the group and the reason for rejection has been acknowledged. 

**5. Final Check**: Before providing your final 'Yes' or 'No', perform a final verification of the agreed set against the two requirements. If any violation is found, you must speak up before committing.
<!-- SLOW_UPDATE_END -->
