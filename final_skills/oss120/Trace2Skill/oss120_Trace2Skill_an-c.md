## Greedy Smallest‑Numbered Group Selection
- When an agent is eligible to choose a group (i.e. after all higher‑priority neighbors have finalised), it selects the smallest integer `g` in the range `1…K` (with `K = Δ + 1`) such that no neighbor reporting `FINAL:YES` already uses `g`. The greedy rule always finds a free group because at most `Δ` groups are occupied by immediate neighbours.

## Conflict Detection and Resolution
- Whenever an agent receives a message (provisional or final) that uses the same group as its own current group, it compares priorities. If the neighbor has higher priority, the agent relinquishes its group, chooses the next smallest permissible group according to the greedy rule, and broadcasts the updated group (still `FINAL:NO` until all higher‑priority final messages are received, after which it may send `FINAL:YES`). The process repeats until no adjacent agents share a group.

## Final Group Commitment and Acknowledgment
- After an agent has selected a conflict‑free group and all higher‑priority neighbours are final, it sends a message with `FINAL:YES`. It must then receive at least one correctly formatted message from each neighbor (any such reply counts as an acknowledgment) before treating its own assignment as settled. Once acknowledgments are obtained the agent ceases all further group updates.

## Neighbor Discovery Phase
- During the first two synchronous delivery rounds each agent sends the standardized message containing its full neighbor list and `GROUP:NONE`. Upon receiving a neighbor’s message the agent stores the neighbor’s list and current group. The exchange repeats until a matching reply has been received from every adjacent neighbor, guaranteeing a consistent view of the immediate topology before any group is locked.

## Deterministic Priority Order
- Each agent computes a deterministic priority from its identifier using lexicographic (alphabetical) order – a smaller name means higher priority. An agent may only finalise its group after it has received a `FINAL:YES` message from every neighbor that has higher priority. This total order creates a clear turn‑taking sequence and prevents deadlock.

## Provisional (Tentative) Group Proposals
- Before emitting a `FINAL:YES` message an agent may broadcast a provisional group (`FINAL:NO`). Provisional groups are changeable. If a provisional group conflicts with a higher‑priority neighbor’s final group, the lower‑priority agent must immediately recompute a different group using the greedy rule and resend a new provisional message.

## Message‑Budget Discipline
- Agents may send at most five synchronous messages to each neighbor. Recommended allocation: rounds 1‑2 for neighbor‑discovery, round 3 for provisional proposals, round 4 for final commitments, round 5 for acknowledgments and any last‑minute conflict adjustments. After five messages to a neighbor the agent must stop sending further requests and decide based on the information already gathered.

## Standardized Message Template
- All outbound messages must be a single line of exactly the form `NAME:<my_id>; NEIGHBORS:[<comma‑separated neighbor ids>]; GROUP:<int|NONE>; FINAL:<YES|NO>`. `GROUP` holds the numeric group currently chosen (or `NONE` if undecided). `FINAL` is `YES` when the group is locked, otherwise `NO`. Every message an agent sends must contain all four fields in this order and no other text.