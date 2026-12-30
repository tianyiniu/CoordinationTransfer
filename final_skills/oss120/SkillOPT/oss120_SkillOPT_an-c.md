

### Response Format
All messages sent by an agent must be a single JSON object on one line with the exact keys:
```json
{"name": "<agent_name>", "neighbors": ["<neighbor1>", "<neighbor2>", ...], "preferredGroup": <int>|null}
```
If the agent has not decided on a group, set `preferredGroup` to `null`. No additional text or explanations are allowed.

### Knowledge Propagation Rule
- On each turn, include **all** neighbor group information you currently know in the JSON payload you send to neighbors.
- If you lack a neighbor's group, set that neighbor's `preferredGroup` to `null` and explicitly request only the missing neighbor(s).
- Do **not** repeat a full neighbor list that you have already shared; instead, reference the previously communicated list and ask only for the unknown parts.
- After receiving neighbor group data, update your internal map and include the updated map in subsequent messages.
