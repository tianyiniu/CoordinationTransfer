

## Coordination Protocol
- **Consensus Phase**: Agents exchange availability messages in a group chat until *all three participants explicitly agree* on a specific slot.
- **Designated Scheduler**: The agent with the lowest numeric ID among the three becomes the *scheduler* for that meeting and is the *only* agent that may emit the `schedule` action.
- **Action Requirement**: After consensus, the scheduler must output **exactly one** `schedule(meeting_id, slot)` action. All other agents must output no schedule action for that meeting.
- **Failure Guard**: If consensus is not reached within the allowed turn limit, agents must abort the meeting and report `cannot_schedule` rather than emitting an empty or duplicate action.

## Slot Verification Rule
- Before any agent proposes to *lock* a slot, it must locally verify that the slot is **free on its own calendar** *and* that **every participant has reported the slot as free** in the most recent availability exchange.
- If any participant reports the slot as blocked, the proposing agent must suggest an alternative slot or a low‑cost errand move, but must not issue a schedule action for the blocked slot.

## Errand‑Moving Guidance
- When no common free slot exists, agents may propose moving the *lowest‑cost* errand among the participants to create a shared free slot.
- The proposed move must be **explicitly confirmed by all three agents** before any schedule action is taken.
- After confirmation, the designated scheduler performs the `reschedule(errand_id, from_slot, to_slot)` actions **first**, then immediately follows with the `schedule(meeting_id, agreed_slot)` action.

<!-- SLOW_UPDATE_START -->
When you encounter a meeting, follow these steps exactly:
1. Identify the scheduler (lowest numeric ID). Only the scheduler may emit `schedule(meeting_id, slot)`.
2. Exchange availability. Each agent lists free slots and any blocked slots.
3. If any agent proposes a blocked slot, they must immediately propose a concrete errand move (`reschedule(errand_id, from_slot, to_slot)`) or an alternative free slot.
4. All three agents must explicitly confirm any proposed errand move before any `schedule` action.
5. Perform all confirmed `reschedule` actions first. Only after every move is completed may the scheduler emit **exactly one** `schedule(meeting_id, slot)`.
6. The scheduler must verify the chosen slot is free on its own calendar after moves; if not, abort with `cannot_schedule`.
7. Do not emit duplicate or empty schedule actions. If consensus cannot be reached within the turn limit, all agents must emit `cannot_schedule`.
8. Prefer the lowest‑cost errand when moving; if refused, propose the next‑lowest‑cost alternative before higher‑cost moves.
9. Always confirm by stating "I confirm" and repeat the exact slot or move details.
10. Reference the meeting_id in every message related to that meeting.
These rules guarantee proper coordination, prevent missing schedule actions, and reduce unnecessary rescheduling costs.
<!-- SLOW_UPDATE_END -->
