## Mutual 2‑Step Handshake
- Before finalising a partnership, an agent must perform a two‑step handshake. 1. An agent that wishes to pair sends a proposal to a neighbour and waits for an explicit acceptance that references the proposer. 2. Only after the neighbour’s acceptance is received does the agent lock the pair and send a final confirmation that names the partner. No pairing is deemed final until both parties have sent and received the mutual confirmation.

## Exclude Unavailable or Already Paired Neighbours
- Agents keep a local table of each neighbour’s last reported partner. Before sending a proposal, the agent checks that the neighbour’s last report is not "Paired with Y" or "None" and does not name another partner. The table is refreshed after every round, discarding stale information when a neighbour changes its partner or status.

## Immediate Broadcast of Pair Status
- Once a pairing has been confirmed, an agent must immediately broadcast a status message to every neighbour that names the partner ("Paired with X"). This message is sent before any new proposals are processed so that all neighbours can treat the agent as unavailable for further attempts.

## Avoid Double‑None and Fallback Strategy
- An agent may answer "None" only when every neighbour is already paired with another agent or has explicitly denied pairing. If no such neighbour exists, the agent must not send "None" until it has attempted pairing with all eligible neighbours. When all available neighbours have been rejected, the agent may adopt a fallback rule: any neighbour whose previous reply was "None" becomes a candidate; the agent sends a proposal, and if that neighbour confirms, the pair is locked. This guarantees that at least one endpoint of every edge participates in a pair, preventing illegal "None‑None" edges.

## Deterministic Partner Selection Priority
- A free agent orders its neighbours deterministically each round: 1. Filter to neighbours that are free according to the status table. 2. Among those, choose the one with the smallest remaining degree (fewest still‑free neighbours). If tied, pick the lowest identifier. 3. If all candidates have equal degree, fall back to the first neighbour in alphabetical order. This ordering is used every round to avoid arbitrary, conflicting proposals.