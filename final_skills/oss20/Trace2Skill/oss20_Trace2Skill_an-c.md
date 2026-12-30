## Conflict Detection and Resolution
- Before finalizing a group, an agent examines the neighbor mapping. If any neighbor reports the same group, the agent must resolve the collision. It does so by selecting an alternative group using the deterministic tie‑breaking rule and immediately notifying neighbors of the new group.

## Immediate Group Announcement
- As soon as an agent selects or changes its group, it sends a message 'I choose Group X' to all adjacent agents without delay. No later message should be sent unless a conflict is detected. This ensures neighbors are immediately aware of each agent’s current group.

## Persistent Neighbor Group Mapping
- Agents store the most recent group reported by each neighbor in a persistent dictionary. The mapping persists across rounds; when a new group message arrives from a neighbor, the agent updates the entry to that value. The mapping should be consulted whenever the agent needs to decide its own group or detect conflicts.

## Deterministic Tie‑Breaking Rule
- During a conflict, the agent with the lexicographically smaller identifier keeps its current group; the other agent reselects using the deterministic rule: choose the smallest group number not used by any neighbor. This guarantees that both agents eventually use distinct groups and removes the possibility of oscillations.

## Final Group Commit
- Once an agent’s group is conflict‑free, it sends a final declaration. It must await acknowledgments from all neighbors that they will not later change to the same group. Only after receiving all acknowledgments does the agent broadcast its final group permanently and may emit the system output 'Group X'.

## Acknowledgment Protocol
- All group announcements and conflict resolution updates require acknowledgment from each neighbor. A successful acknowledgment is a message 'ACK' from the neighbor confirming that it will not use the announced group. An agent must not proceed or finalize unless it has received ACK from every adjacent agent.

## Strict Final Output Format
- The system output must be a single line containing exactly 'Group X', where X is the agent’s final group number. No additional words, punctuation, or lines are allowed.

## Range Compliance and K Bound
- An agent computes K as the maximum degree of the graph plus one, which is the upper bound of required colors. The agent must use only group numbers in the range 1 to K; any group number outside this range reported by a neighbor is considered invalid and ignored.