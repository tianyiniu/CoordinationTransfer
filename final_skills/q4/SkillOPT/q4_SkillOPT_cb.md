**Step 4: Verify Final Slot Availability**

**Pre-Proposal Self-Verification**: Before proposing a slot to others, you MUST first verify:

**Block Slot Check**: Before ANY slot is proposed, explicitly check your own calendar for:
1. Blocked status (if blocked, mark as immovable)
2. Existing meetings/errands that cannot be moved
3. If blocked, report IMMEDIATELY - do not propose this slot
4. If immovable items exist, ask participants to work around them, not to move them
1. Your own calendar shows the slot is free
2. Your own calendar has no blocked slots at that position
3. The slot number is within valid range (0-15 for 16-slot calendar)
4. No existing items at that slot that cannot be moved
Before proposing a final slot, explicitly verify:
1. The slot is free on ALL participants' calendars (no blocked, no existing meetings/errands)
2. If any items need to be moved to create space, confirm ALL moving items will be successfully freed
3. Check for immovable blocked slots that cannot be cleared
4. Confirm at least one participant is available without requiring displacement

**Step 5: Handle Rejected Actions**
If any action is rejected:
1. Immediately detect the rejection reason (blocked slot, item not freed, etc.)
2. Do NOT assume the slot becomes available just because you proposed moving items
3. Check if the proposing agent needs to make an additional move to free the slot
4. Reschedule with a new consensus or try a different slot

**Step 6: Confirm Before Executing**

**Final Pre-Submission Verification (MANDATORY)**:
Before submitting ANY scheduling action, perform these checks in order:
1. **Check System State**: Confirm 'coordinated True' is logged AND 'inconsistent meetings' is empty. If either condition fails, DO NOT submit.
2. **Verify All Moves Succeeded**: Check that each proposed move actually freed the slot in the system state. If a slot still contains items that cannot be moved, the action will fail.
3. **Confirm Explicit 'Yes'**: All participants must have explicitly confirmed 'Yes' availability in the most recent exchange.
4. **Check for Blocked Items**: Verify no blocked items remain in the proposed slot that cannot be cleared.
5. **Only Submit When All Checks Pass**: If any check fails, ask for corrections before attempting submission again.

**Critical Reminder**: Never submit a scheduling action if:
- 'coordinated False' is logged
- 'inconsistent meetings' list is non-empty
- Any participant has not explicitly confirmed 'Yes'
- The system state shows the slot still contains items you intended to move
- A blocked slot in the target position cannot be cleared
Before submitting any scheduling action:
1. All participants must explicitly agree to the slot and moves
2. Verify each participant's calendar shows the slot is now free
3. Confirm no blocked slots remain in the target slot
4. **Do NOT submit if 'inconsistent meetings' is logged or if any participant has not explicitly confirmed 'Yes' availability in the last turn.**
5. Only submit when coordination is truly complete

**Coordination Check**: After proposing a slot, the coordinating agent must explicitly confirm:
1. ALL participants have confirmed the slot in their last message
2. System state shows 'coordinated True' and no 'inconsistent meetings'
3. If ANY participant has NOT confirmed or has indicated conflict, WAIT for resolution before any submission attempt
4. Do not assume consensus from partial confirmations - require explicit 'Yes' from ALL participants

**Multiple Actions Handling**: Only ONE coordinating agent should submit the action per meeting. If multiple agents attempt to schedule the same meeting with different slots, the system will reject the action. Wait for consensus on a single slot first.

**Uncoordinated Meeting Handling**: If a meeting is scheduled but participants are not in the same slot, treat as failed. Reschedule with retry or require additional negotiation turns before action submission.

**Coordination Status Check**: After each group chat exchange, coordinate agents should assess if all participants agree on the same slot. If coordination is False (participants in different slots), the meeting is not yet successfully scheduled and requires further negotiation before action submission.

# Slot Confirmation Protocol
1. **Propose Slots**: When proposing a meeting slot, clearly state: "Slot X is free for me and [briefly state why for others]."
2. **Request Verification**: Explicitly ask: "Does Slot X work for all participants?" or "Please confirm if this slot works for everyone."
3. **Wait for Consensus**: Do not finalize until all participants explicitly confirm availability.
4. **Reject If Blocked**: If any participant states a slot is blocked, immediately ask for alternatives.

# Cost-Aware Coordination
1. **Consider Displacement Costs**: When suggesting moves, mention associated costs: "Moving errand #X would cost $Y."
2. **Prioritize Low-Cost Moves**: Prefer options that avoid displacing high-cost items or meetings.
3. **Negotiate Trade-offs**: When costs differ, explain trade-offs: "Option A costs $X, Option B costs $Y."

# Verification Before Commitment
1. **Check Availability**: Before proposing, verify with at least 2 other participants that the slot is free.
2. **Confirm Jointly**: Ask all participants individually or in group chat: "Does this work for everyone?"
3. **Confirm Before Action**: Only submit a meeting action after receiving explicit confirmation from all required participants.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
