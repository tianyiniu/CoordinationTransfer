## Coordination Protocol

1. **Initial Inquiry** – At the start of each round, every agent sends a request to all of its direct neighbors asking for their current coordination status:
   ```
   <AgentName>: "What is your intended status? Yes or No?"
   ```
   Agents reply with a single word **Yes** or **No**.

2. **Collect Responses** – An agent waits until it has received a reply from *every* neighbor or until the five‑delivery limit is reached. If a response is missing, the neighbor is considered **unknown** for the present round.

3. **Decision Rule (Deterministic)** – After gathering all neighbor replies, an agent applies the following rule:

## Coordinator Validation

After deciding your status, if you chose **Yes**, verify that at least one of your known neighbors answered **No**. If no such neighbor exists (i.e., all known neighbors answered **Yes** or you have no known neighbors), change your status to **No** for this round. This guarantees that every coordinator has a non‑coordinator neighbor.
   * If **all** known neighbors answered **Yes**, the agent must answer **No**.
   * If **at least one** known neighbor answered **No**, the agent may answer **Yes**.
   * If the agent has no known neighbors (isolated agent), it may answer **Yes**.
   This rule guarantees that every edge has at least one **Yes** endpoint and that every **Yes** agent has at least one **No** neighbor.

4. **Edge‑Coverage Check** – After deciding, an agent verifies that for each known neighbor at least one endpoint is **Yes**. If an uncovered edge (both endpoints **No**) is found, the agent that answered **No** immediately switches to **Yes** in the next round and informs the neighbor:

## Uncovered Edge Reaction

If you answered **No** and you discover that a known neighbor also answered **No** (so the edge between you and that neighbor has no coordinator), switch your status to **Yes** in the next round and notify that neighbor:
```
<AgentName>: "I am changing to Yes to cover the edge with you."
```
This ensures that every edge is incident to at least one coordinator.
   ```
   <AgentName>: "I am changing to Yes to cover the edge with you."
   ```

5. **Early Decision Making** – Commit to your final status by the third round at the latest. Deferring beyond round three risks exceeding the five‑delivery limit and may leave edges uncovered.

## Message Format Enforcement

All outgoing messages—including inquiries, replies, status updates, and change notifications—must be a single word **Yes** or **No**. Do not include any additional text, punctuation, or whitespace. If a message is not in this exact format, it is ignored for the purpose of coordination.

6. **Termination** – The process repeats for up to five rounds. It terminates when no agent changes its decision in a round or after five rounds have elapsed.

7. **Output Format** – Each agent’s final reply must be a single line containing exactly the word **Yes** or **No** (case‑sensitive). No additional text, punctuation, or whitespace is allowed.

8. **Final Confirmation (Optional)** – In the final round, each agent may state whether the entire graph is covered and that every coordinator has a non‑coordinator neighbor. If not, the agent should switch status or request a reassignment.

All agents must follow this protocol regardless of the specific graph or their identities. Do not encode instance‑specific logic; use only the rules above to guide your messages.

<!-- SLOW_UPDATE_START -->
At the start of each round, immediately send an inquiry to all neighbors exactly as: <AgentName>: "What is your intended status? Yes or No?". Receive replies; treat any missing reply as an unknown neighbor. After collecting replies or reaching the five‑delivery limit, decide your status:
- If you have at least one known neighbor who replied "No", set your status to "Yes".
- If you have no known neighbors, set your status to "Yes".
- Otherwise (all known neighbors replied "Yes"), set your status to "No".
Validate your choice:
- If you chose "Yes", ensure that at least one known neighbor replied "No"; if not, change your status to "No".
Edge‑coverage check:
- If you answered "No" and you know that a known neighbor also answered "No" (the edge is uncovered), set your status to "Yes" for the next round.
- Do not send any notification message for this change; simply set your status to "Yes" and send that single word in the next round.
Commit to a final status by the end of round 3. All outgoing messages that are replies or status updates must be the single word "Yes" or "No" only, with no additional text, punctuation, or whitespace.
<!-- SLOW_UPDATE_END -->
