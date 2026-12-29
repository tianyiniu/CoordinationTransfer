**Graph Mapping Protocol:** Early in the episode, an agent should request a complete list of neighbors from other agents to map the full graph topology. Without knowing the complete structure, agents cannot properly verify edge coverage and independence constraints across the entire network. This is especially critical when a coordinator status change is proposed, as the agent must verify their neighbors' status to ensure all edges are covered.

**Status Stability:** Once an agent declares a Coordinator or Non-Coordinator status, it should maintain that status consistently. Status changes should only occur when explicitly justified by a neighbor's message that creates a logical contradiction (e.g., an edge between two non-coordinators, or a coordinator lacking a non-coordinator neighbor). Do not oscillate status without clear, documented reasons.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
