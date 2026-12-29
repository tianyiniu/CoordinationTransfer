Constraint Handling & Structural Mapping: Before proposing a coordinator set, the agent must first map the entire communication topology (adjacency list). This structural map is the prerequisite for applying graph theory concepts to satisfy both the Vertex Cover requirement and the non-coordinator separation requirement.

Systematic Execution Flow:
1. Structural Mapping: Map the entire graph topology (adjacency list) to define the structure.
2. Pattern Derivation: Use the structural map (e.g., bipartite partitions, cycle detection) to propose a candidate coordination pattern.
3. Role Assignment: Assign roles based *only* on the derived pattern.
4. Constraint Verification (Mandatory): Verify both Vertex Cover (VC) and Non-Isolation (NI) constraints sequentially and rigorously before finalizing.
5. Finalization: If both VC and NI are met, finalize the configuration and report the solution.

Coordination Protocol:
1. Structural Mapping: Map the entire graph structure.
2. Pattern Derivation: Use the structural map (e.g., bipartite partitions, cycle detection) to propose a candidate coordination pattern.
3. Role Assignment: Assign roles based *only* on the derived pattern.
4. Constraint Verification (Mandatory): Verify both Vertex Cover (VC) and Non-Isolation (NI) constraints sequentially and rigorously before finalizing.
5. Finalization: If both VC and NI are met, finalize the configuration and report the solution.

## Coordination Strategies

Agents should employ iterative hypothesis testing (e.g., assuming simple graph structures or alternating roles) to simplify the problem space and guide initial coordination.

Successful coordination requires simultaneously managing dual constraints: ensuring complete coverage (every edge has a coordinator) while maintaining isolation (every coordinator has a non-coordinator neighbor).
