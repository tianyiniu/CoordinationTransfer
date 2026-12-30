## Compute Intersection of Feasible Slots
- After receiving all participants’ inventories, each agent computes the set of feasible slots: the intersection of slots that are free for every participant, extended with any slot that can be made free by a low‑cost errand move reported by a participant. If this intersection is empty, agents request from each participant the list of slots they could free (including the move cost) and recompute the intersection. Only slots in the final feasible set may be proposed as meeting times.

## Initial Availability Broadcast & Constraint Disclosure
- At the start of the group chat for any new meeting, every participant must broadcast a concise inventory of its calendar constraints. The broadcast must list (a) all slots that are currently free, (b) all slots that are blocked and cannot be moved, and optionally (c) any slots that could become free by moving a personal errand, together with the estimated private cost of that move. No slot that appears in the blocked list may be proposed.

## Three‑Step Consensus Protocol (Propose‑Confirm‑Lock)
- Agents follow a three‑step consensus protocol for every meeting: 1. **Propose** – An agent proposes a single slot from the feasible set, phrasing it as “Propose slot X for meeting M?”. 2. **Confirm** – Each participant replies with an explicit affirmation “Confirm slot X” (or with a rejection that includes alternative slots and costs). No further proposals are made until all replies are received. 3. **Lock** – Once every participant has sent a Confirm for the same slot, every agent independently issues a schedule action for that meeting (e.g., `schedule <meeting_id> slot <slot_number>`) and also broadcasts a “Lock slot X” message. The meeting is considered finalized only after the lock is recorded by all agents.

## Low‑Cost Errand Relocation Procedure
- When a participant cannot attend a proposed slot because it is occupied by a personal errand, it may offer to relocate that errand. The offer must specify the errand’s current slot, the target free slot, and the private cost of the relocation (e.g., “I can move my errand from slot 12 to slot 4 at cost 7”). Errands marked as high‑cost may be offered only if no lower‑cost alternative exists for any participant. The group may accept the relocation only after all participants acknowledge the cost and confirm that the resulting slot is acceptable. The slot with the minimal total relocation cost across all participants is preferred.

## Rescheduling Existing Meeting Protocol
- To move an already‑scheduled meeting, any participant must send a structured move‑proposal message to all participants of that meeting containing: `meeting_id`, `current_slot`, `proposed_new_slot`, and a brief justification. The move is executed only after every participant of the original meeting replies with an explicit acceptance. If any participant rejects, the proposal is aborted and the original meeting remains unchanged. After a successful move, all affected agents broadcast a confirmation of the updated slot.

## Shared Schedule Synchronization & Registry
- All agents maintain a shared dictionary `meeting_schedule` that maps each confirmed slot to its meeting ID and participant list. Whenever a meeting is locked, every participant broadcasts an update `meeting_id, slot, participants`. Before proposing or accepting a slot, agents consult `meeting_schedule` to ensure the slot is not already occupied. The dictionary is updated atomically after each lock.

## Action Formatting & Validation
- All schedule‑related actions must conform to a fixed schema. A scheduling action must be of the form `schedule <meeting_id> slot <slot_number>`. A move‑proposal action must include the fields `type`, `item_id`, `from_slot`, `to_slot`, and `justification`. Agents must validate the structure before sending; malformed actions are rejected by the system.

## State Management & Meeting State Variables
- Each agent tracks a local `meeting_state` for every ongoing negotiation with values {idle, pending, confirmed, final}. When a proposal is sent the state becomes *pending*; after all participants send Confirm the state moves to *confirmed*; after broadcasting the lock it becomes *final*. If any required acknowledgment is missing, the proposer aborts the pending proposal, resets the state to *idle*, and starts a new round. An internal variable `agreed_slot` records the slot once consensus is reached and prevents further proposals for that meeting.

## Participant‑Only Communication
- All messages concerning a specific meeting must be addressed only to the three participants of that meeting. Agents must filter outgoing messages to this participant list and ignore any direct or group messages that involve non‑participants. If a non‑participant receives a meeting‑related message, it must discard it without replying.

## Cost Thresholds & Preference
- Agents treat a personal errand move as low‑cost if its private cost is below a configurable low‑cost threshold (e.g., 50). Moves above a higher threshold (e.g., 150) are considered high‑cost and should be proposed only when no low‑cost alternatives exist for any participant. The total cost of all moves required for a slot is compared against alternative slots, and the slot with the minimal total cost is selected.