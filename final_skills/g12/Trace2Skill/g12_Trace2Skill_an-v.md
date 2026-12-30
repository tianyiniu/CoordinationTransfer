## [Rule Verification]
- Ensure that the set of 'No' agents forms an independent set, meaning no two 'No' agents are neighbors. Before final submission, verify that every edge in the graph has at least one coordinator ('Yes') and that every coordinator has at least one non-coordinator neighbor ('No'). If an edge is uncovered (both endpoints are 'No'), the agent with the alphabetically lower name must switch to 'Yes'. If a coordinator is found to have only 'Yes' neighbors, that agent must switch to 'No' or coordinate a neighbor to switch to 'No' while maintaining edge coverage.

## [Coordinator Consensus]
- Once the network map is complete, propose a specific coordinator set and reach a consensus with all neighbors on a single, unified set of roles. Explicitly confirm that all agents have agreed on this specific set and will adhere to the roles dictated by it. Do not provide a final 'Yes' or 'No' answer until a unified, valid set is reached.

## [Topology Mapping]
- Actively map the entire network by requesting neighbor lists from neighbors and relaying this information to build a complete adjacency list of all agents. Verify the topology by cross-referencing neighbor lists and requesting neighbors to confirm specific connections to resolve any ambiguities before determining coordinator roles.