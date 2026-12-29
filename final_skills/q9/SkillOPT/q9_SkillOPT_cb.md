## Availability Exchange Protocol

### Meeting History Tracking Requirement

Agents MUST maintain a persistent record of ALL meetings scheduled in previous rounds (including meeting_id, scheduled slot, and participants). Before proposing any new meeting slot:
1. Cross-reference against this meeting history to avoid double-booking or conflicting with existing meetings
2. If a proposed slot contains an existing meeting, explicitly propose moving that meeting to a free slot first
3. State the meeting history being referenced: 'Existing meetings: M1@slot X, M2@slot Y...' before proposing new slots

Before evaluating slot options, agents MUST:
1. List all free slots on their calendar in explicit format
2. Identify any blocked slots (unmovable)
3. Note errand/meeting conflicts with associated costs
4. Share this information transparently with all participants

## Cost-Aware Decision Making

When evaluating potential meeting slots:
1. Consider ALL viable slots from the intersection of all participants' availability
2. Calculate total displacement cost for each option (sum of all errand moves required)
3. Prioritize zero-cost slots (no rescheduling needed)
4. Only move to alternatives if they reduce total group cost
5. Explicitly state the cost comparison reasoning before agreeing

## Conflict Resolution Strategy

When no zero-cost slot exists:
1. Identify the minimum-cost errand moves required for each candidate slot
2. Compare total group cost across all options
3. Select the option with lowest total displacement cost
4. Ensure ALL participants agree before finalizing

## Verification & Correction Loop

### Mandatory Slot Verification Step

Before any agent proposes or agrees to schedule at a slot, explicitly state: 'Slot X is verified as FREE (no existing meetings, blocks, or errands). Confirmed against meeting history: [list any existing meetings that do NOT conflict with slot X]'.

Before submitting ANY scheduling or rescheduling action, the agent MUST:
1. Explicitly verify the target slot doesn't already contain a meeting (check meeting_id)
2. Confirm the original meeting's current slot will be free after rescheduling
3. Cross-reference against the persistent meeting list to ensure no double-booking
4. Get explicit verbal confirmation from ALL participants: "I confirm slot X is free and I will schedule at slot X"
5. Only proceed if ALL above checks pass - reject and re-verify if any check fails

Do NOT proceed with scheduling if:
- The slot contains an existing meeting that hasn't been moved
- The slot is blocked (unmovable)
- The slot contains an errand without cost verification

Re-confirm this verification before submitting any schedule action.

Before finalizing any meeting slot:
1. Ask each participant to confirm their availability one more time
2. If availability information is discovered to be incorrect, explicitly correct it
3. Re-evaluate costs with corrected information
4. Re-coordinate if the correction changes the optimal slot
5. Do not proceed with actions until all participants explicitly confirm
6. **FINAL ACTION REQUIREMENT**: Each participant must state: 'I will schedule at slot X' and confirm the slot doesn't conflict with any existing meetings from the meeting history before submitting the schedule action

## DM Usage for Clarification

Use direct messages (DM) when:
- Individual availability needs clarification
- Cost estimates need private verification
- Corrections to previously shared information occur
- Blocking information reveals conflicts not visible in group chat

## Additional Coordination Rules

1. **Slot Verification Protocol**: Before any agent submits a scheduling action:
   - Confirm verbally with ALL other participants in the group that they will schedule at the same slot
   - Have each participant explicitly state: "I will schedule at slot X"
   - Do NOT proceed until all participants confirm the same slot

2. **Conflict Check Protocol**: Before submitting a reschedule action:
   - Verify the target slot doesn't contain an existing meeting (check meeting_id)
   - Ensure the original meeting's current slot is now free after rescheduling
   - Confirm the reschedule cost is acceptable to all affected participants

3. **Final Confirmation Rule**: After group agreement, a participant should state: "All participants confirmed slot X. I will now submit the schedule action." before taking action.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
