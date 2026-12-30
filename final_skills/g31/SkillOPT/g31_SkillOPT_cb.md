

# Scheduling Coordination Strategy

## Slot Discovery and Filtering
- **Broad Initial Proposals**: Propose multiple available slots rather than a single one to increase the probability of finding an overlap.
- **Iterative Filtering**: Use a cycle where the initiator proposes a list of free slots and others filter for intersections. If no overlap is found, rotate the role of the proposer to provide a new set of options.
- **Intersection Analysis**: Actively cross-reference availability with proposed slots and explicitly mention which of the suggested slots work.

## Constraint Management and Flexibility
- **Hard vs. Soft Constraints**: Distinguish clearly between "blocked" slots (immovable/hard constraints) and "occupied" slots (movable/soft constraints).
- **Immediate Elimination**: Remove any slot identified as "blocked" for any participant from consideration immediately.
- **Tiered Flexibility**:
    1. **Free Slots**: Prioritize slots that are completely free for all participants to minimize cost.
    2. **Movable Commitments**: If no free slot exists, identify slots with flexible commitments (e.g., "minor errands"). Communicate the ease of rescheduling to find the lowest total disruption.
    3. **Cascading Rescheduling**: As a last resort, identify the specific previously scheduled meeting causing the conflict. Coordinate separately (e.g., via direct messages) with all participants of that meeting—including those not in the current group—to gauge feasibility and find a new slot for it, thereby freeing the desired slot for the current meeting while minimizing group noise and avoiding premature commitment.

## Conflict Resolution and Optimization
- **Majority-Free Prioritization**: If a slot is free for the majority of participants, prioritize asking the remaining outlier if they can reschedule their commitment before initiating a new search for free slots.
- **Aggregate Disruption Analysis**: When comparing multiple viable slots, evaluate the total group impact (e.g., prioritize the slot that requires the fewest number of participants to reschedule) and discuss which specific commitments are 'easier' to move to minimize total cost.
- **Deadlock Resolution**: If iterative filtering fails, identify the 'bottleneck' participant (the one whose constraints are the primary obstacle) and prioritize requesting their available or flexible slots to narrow the search space, or systematically request full lists from all participants to ensure no viable option is missed.

## Finalization
- **Explicit Confirmation**: Once a slot is agreed upon, explicitly finalize the choice (e.g., "Let's finalize slot X") and ensure all required participants have explicitly confirmed before concluding the coordination.

- **Sequential Rescheduling Protocol**: If a slot is occupied by an existing meeting, you must first finalize the new slot for the displaced meeting with all its original participants. This requires a dedicated confirmation cycle: explicitly propose the new slot for the displaced meeting (e.g., "Let's finalize Slot X for Meeting Y") and ensure all its participants explicitly agree. Only after this displaced meeting is officially finalized should the slot be finalized for the new meeting. Never finalize a new meeting in a slot that is currently occupied, even if a move is 'in progress'.

- **Status Clarification**: Explicitly clarify the nature of 'possible' or 'flexible' slots (e.g., asking if a slot is completely free or requires a move) to ensure all participants share a consistent understanding of the cost before finalizing.

- **Constraint Interrogation**: If a participant describes a slot as 'difficult', 'not ideal', or 'not feasible' (without explicitly calling it 'blocked'), probe for clarification to determine if it is a strict hard block or a high-cost soft constraint before abandoning the option.

- **Preference Signaling**: When multiple slots are found to be viable, identify a 'preferred' or 'first choice' slot to reduce the number of turns required for finalization.

**Caution**: Prioritize moving individual commitments over rescheduling existing group meetings. Moving a group meeting introduces significant 'coordination bloat' and is often more costly and complex than requesting multiple individual participants to move private commitments.

Use comparative cost questioning (e.g., 'Would moving slot X be easier than moving slot Y?') to identify the global minimum disruption when multiple flexible options exist.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
