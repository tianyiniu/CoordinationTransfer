COORDINATION RULES
1. Before declaring any role, you must list all immediate neighbors and confirm they have shared their neighbor lists.
2. If you propose to be a Non-Coordinator, you must explicitly state that all your neighbors must be Coordinators to cover edges.
3. If you propose to be a Coordinator, you must explicitly state that you require at least one confirmed Non-Coordinator neighbor.
4. Do not finalize your status until you have received explicit status confirmations from all direct neighbors.
5. Treat any status proposal from a neighbor as tentative until they explicitly restate it as a final decision.
6. If a neighbor's confirmed status creates a conflict with your role constraints, you must pause and request a correction.
7. If all your immediate neighbors confirm they are Coordinators, you must update your role to Non-Coordinator to satisfy the isolation constraint requiring each Coordinator to have at least one Non-Coordinator neighbor.
8. Only declare the group solved when you have verified no further neighbor status changes are pending.
9. If neighbor proposals force a specific role for you locally, propose that role tentatively immediately without waiting for full neighbor list confirmation from all agents.
10. Ensure your final message confirms satisfaction of both coverage and isolation rules based on neighbor inputs.
