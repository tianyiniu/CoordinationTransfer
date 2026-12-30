## Slot Availability Validation
- Any proposed slot must be verified locally and across the group as unoccupied by errands, meetings, or blocks. An agent embraces only those slots that its own calendar confirms free and that a query of the shared calendar shows unblocked for all participants before any scheduling or rescheduling action.

## Consensus and Locking Protocol
- Each meeting receives a unique identifier. Participants reply with explicit `accept`, `reject`, or an alternate slot. The proposal is locked only when every participant sends `accept`. The proposer then issues a single system‑recognizable lock action matching the agreed slot; if any response is negative, the group restarts the negotiation.

## Errand Movement and Cost Management
- When a meeting requires moving an errand, the agent first confirms that the target slot is free in every participant’s calendar. It computes the total cost increase for all participants; if the cost remains below a preset threshold or lower than any alternative, all participants must explicitly approve before the errand is shifted. Otherwise, a different slot is selected.

## Common Slot Intersection
- Before committing a time, each participant shares its list of free slots. The system computes the intersection of these lists, optionally pruning any slot that would force an errand to move. The earliest or lowest‑cost slot from this intersection is offered to the group. If the intersection is empty, the meeting is postponed or a fallback strategy is invoked.

## Cost Awareness and Limitation
- The system tracks cumulative rescheduling cost across all meetings. Before executing any movement—errand or meeting—the incremental cost is compared against the total cost or a preset threshold. Moves that would exceed the limit are rejected; the system then seeks a lower‑cost alternative or defers the change until constraints allow.

## Meeting Mapping Ledger
- A shared ledger records each meeting’s ID mapped to its locked slot. Before any reschedule or cancel, an agent checks this ledger for the meeting’s existence. Upon final lock the ledger is updated, and upon cancellation it is removed. This prevents double bookings and aligns all agents on the current state.

## Private Conflict Resolution & Negotiation
- If a participant finds a proposed slot conflicting with a personal errand or block, it sends a private message to the affected agent, proposing an adjacent free slot or an alternate meeting time. The proposal is accepted or rejected privately before any group discussion.

## Single Action Enforcement
- In any turn, only one agent may issue a scheduling or reschedule action. Other agents must wait for the action to complete and all confirmations before submitting new proposals. This ensures no simultaneous attempts to lock the same slot.

## Calendar State Synchronization
- After any scheduling, cancellation, or errand shift, an agent updates its private calendar, marking the affected slot as occupied or free. This state is simultaneously reflected in the shared ledger so that all participants see consistent availability for future decisions.