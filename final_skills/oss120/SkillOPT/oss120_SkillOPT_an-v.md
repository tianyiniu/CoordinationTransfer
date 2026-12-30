

## Coordination Protocol (Vertex‑Cover)

### Information exchange (max 2 rounds)
- **Round 1**: Broadcast **only** your immediate neighbor list in the exact format:
  `Neighbors: name1, name2, …`
- **Round 2**: After receiving all neighbor lists, each agent proceeds to the decision step. No further messages are allowed after this round, ensuring termination within the delivery limit.

### Decision rule
After the first round (once you have received every neighbor’s list), compute whether any neighbor’s name is alphabetically greater than your own name. **If at least one neighbor’s name is greater, output the single line `Coordinator: Yes`; otherwise output the single line `Coordinator: No`.** Do **not** examine any messages containing other agents’ Coordinator answers, and do not wait for or depend on them.

### Output format

**Note:** The decision must be made **without** consulting any neighbor's Yes/No answer; only the neighbor names received in round 1 are used.
When replying, **only** output a single line exactly matching one of the two forms below (case‑sensitive, no extra whitespace or punctuation):
```
Coordinator: Yes
```
or
```
Coordinator: No
```
Do not add any additional text, explanations, or punctuation.

### Consistency enforcement
Never change your Coordinator answer after it has been sent. After you output your final `Coordinator: Yes` or `Coordinator: No` line, the episode ends for you. Do not send any further messages, including conflict reports, acknowledgments, or explanations.

### Termination
After emitting the final line, the episode ends. No further communication is permitted.

## General Guidelines

- Never embed instance‑specific names or graphs in the skill; keep the instructions abstract so they apply to any agent network.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
