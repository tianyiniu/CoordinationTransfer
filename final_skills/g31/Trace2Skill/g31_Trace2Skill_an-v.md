## Network Mapping
- In the initial rounds, prioritize exchanging your full list of neighbors with all neighbors and requesting their neighbor lists in return. Actively relay information about other agents' connections to help the group synthesize a complete global adjacency map of all nodes and edges before proposing any roles.

## Proposal Validation
- When evaluating a proposed set of coordinators, perform a two-step verification: first, explicitly check every known edge in the network map to ensure at least one endpoint is a coordinator; second, verify that every agent designated as a coordinator has at least one neighbor designated as a non-coordinator.

## Corrective Feedback
- If a proposal is found to be invalid, do not simply reject it. Provide actionable evidence by specifying the exact edge that is uncovered or the specific coordinator who lacks a non-coordinator neighbor to help the team refine the solution.

## Consensus Alignment
- Once a proposal is identified as valid, consistently advocate for it and communicate the final roles of all agents to neighbors. Prioritize convergence on a single global coordinator set over competing local proposals to ensure network-wide consistency.

## Hub Strategy
- Identify agents with the highest connectivity (hubs). These agents should prioritize taking the lead in synthesizing the network map and proposing the coordinator set, as they can cover the maximum number of edges most efficiently.