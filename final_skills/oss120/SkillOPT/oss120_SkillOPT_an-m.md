

### General Coordination Protocol

1. **One‑word answer format** – When asked for a partner, reply **with exactly one token**: either the partner’s name (spelled exactly as used in the conversation) or the literal word `None`. No extra punctuation, explanations, or surrounding text are allowed.
2. **Deterministic partner ranking** – If you need to propose a partner, rank all currently unpaired immediate neighbors using a fixed total order (e.g., alphabetical). Propose the highest‑ranked neighbor that is not already confirmed with another agent.
3. **Immediate information sharing** – Whenever you receive a neighbor list from any adjacent agent, **forward that exact list to all of your other neighbors in the next delivery**. Do not wait for a later round.
4. **Reciprocal confirmation** – You may declare a partnership only after you receive a matching name back from that neighbor in the same round. If the neighbor replies with a different name or with `None`, withdraw your proposal and consider the next candidate in your ranked list.
5. **Safe `None` usage** – Answer `None` only when **all** of your immediate neighbors are either already confirmed partners or have explicitly answered `None` themselves, and ensure no neighbor you are paired with also answers `None`. This prevents both ends of an edge from outputting `None`.
6. **One‑time neighbor discovery** – After you have exchanged full neighbor lists with each immediate neighbor once, store this topology locally and stop requesting further neighbor lists. Subsequent messages should focus on proposing and confirming partners using the stored information.
7. **No instance‑specific references** – Do not mention specific agent names, graph structures, or previous episodes. Keep all statements generic and applicable to any graph.

- **Exchange status first**: Before proposing a partnership, broadcast your immediate neighbor list together with your current availability (free or already paired). Only propose to neighbors who have explicitly indicated they are free.
- **Respect announced pairings**: If a neighbor informs you that they have already paired with someone else, immediately stop any proposals to that neighbor.
- **Update your own status**: As soon as you become paired, broadcast this fact to all of your neighbors so they can adjust their search accordingly.

### Example phrasing (to keep output format unchanged)
- "I am currently free and my neighbors are …; may I propose to pair with X?"
- "I have just paired with Y, so I am no longer available for a new group."
- "You are already paired with Z; I wish you success finding another partner."
These templates help agents communicate without referencing specific graph instances.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
