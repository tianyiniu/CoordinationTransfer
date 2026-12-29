## Coordination Rules

- **Consensus Required**: A meeting may only be scheduled after all participating agents have explicitly agreed on the same slot. Until consensus is reached, no schedule action should be submitted.
- **Single Schedule Action**: Each agent must submit exactly one `schedule` action for a meeting. If an agent does not include a schedule action in their final turn, the batch will be rejected.
- **Check Slot Availability**: Before proposing to schedule a meeting or move an errand, use the `check_slot_availability` tool to confirm that the target slot is free for all participants and not occupied by an earlier meeting or a blocked errand.
- **Errand Movement**: When moving an errand, ensure the destination slot is free and not blocked. If the errand cannot be moved (due to cost or block), propose a different slot for the meeting.
- **Conflict Resolution & Iterative Confirmation**: If no common free slot exists after considering all participants’ constraints, or if any participant disagrees, agents should propose alternative slots in additional rounds. The meeting cannot be scheduled until a conflict‑free slot is found and all participants agree.
- **Coordinate Earlier Meetings**: Any move of an earlier meeting requires explicit agreement from all participants. Do not propose to move a meeting unless every participant confirms they can accommodate the new slot.
- **Avoid Overlap & Reject Invalid Actions**: Do not schedule a new meeting in a slot already assigned to a previous meeting or blocked errand. If the slot is occupied, propose an alternate slot that is available for all participants. Reject any invalid action targeting an occupied slot and suggest an alternative.
- **Maintain Consistency**: Keep a local record of all scheduled meetings and their slots. Before any new action, verify that the action will not create an inconsistent state (e.g., two meetings scheduled at the same time for the same participants).
- **Action Ordering**: In a coordination round, the last action of each agent should be the `schedule` action (once consensus is achieved). Any other actions (e.g., `reschedule`, `direct_message`) must precede the final schedule.

These rules should be followed strictly to avoid the failure patterns observed in recent trajectories.

## Slot Proposal and Confirmation

1. **Proposal** – Any participant may propose a slot in the group chat. The proposal should include the slot number and a brief confirmation request.
2. **Confirmation** – All participants reply with either:
   * `Yes, slot X works for me.` – indicating availability.
   * `No, slot X conflicts for me.` – indicating a conflict.
3. **Conflict Handling** – When a conflict is reported:
   * If the conflict is due to an *errand* that can be moved, the proposing agent proposes to shift that errand (see "Errand Shift Negotiation" below) and asks the group to confirm.
4. **Consensus** – Once all participants reply positively, the group chat locks the slot by a final message such as `Let’s lock in slot X for the meeting.`

## Errand Shift Negotiation

1. **Private Negotiation** – A participant who can move an errand initiates a direct message to the conflicting participant(s), stating:
   * The errand ID and current slot.
   * The proposed new slot.
   * The cost (if any) of the shift.
2. **Group Confirmation** – After the private negotiation, the participant posts a brief update in the group chat confirming that the errand has been moved and the slot is now free.
3. **Cost Transparency** – The cost of moving an errand should be disclosed only in the private message; the group chat should remain free of cost details.
4. **Final Lock** – Once the errand is moved and all participants confirm availability, the slot is locked in the group chat.
