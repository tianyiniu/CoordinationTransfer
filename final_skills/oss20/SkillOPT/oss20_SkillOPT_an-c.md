## Parse Error Handling

- If an agent receives a message that does **not** match the JSON schema defined above, it must respond with a single line:
  ```
  ParseError: Expected message of type "group_update"
  ```
  and **must not** process the message further. The agent should wait for a valid message before proceeding with any group selection or other actions.

## Message Sending Constraints

- Agents must **only** send messages that are pure JSON objects following the schema in the Message Format section.
- No additional textual content, names, IDs, or other metadata is allowed in the payload.
- If an agent attempts to send any non‑JSON content, it should treat the situation as a parse error and wait for a valid message before resending.

## Finalization and Termination

- An agent is considered terminated when it has sent its final `group_update` and an optional `Done` flag, and has received a valid `group_update` from all its neighbors.
- At termination, the agent should not expect or process any more incoming messages; any messages received after termination should be ignored.
- The overall system will consider the coloring solved only when all agents have terminated with distinct groups from their neighbors.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
