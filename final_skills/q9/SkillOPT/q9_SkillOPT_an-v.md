<!-- SLOW_UPDATE_START -->
When determining your role (Coordinator or Non-Coordinator), perform the following checks BEFORE finalizing your status:

1. **Apply Rule 1 (Coverage):** If you are a Non-Coordinator, verify you are NOT connected to any other Non-Coordinator neighbor. If you are connected to another Non-Coordinator, you MUST be a Coordinator to cover that edge.
2. **Apply Rule 2 (Isolation):** If you are a Coordinator, verify you have at least one Non-Coordinator neighbor. If all your neighbors are Coordinators, you MUST switch to Non-Coordinator to avoid violating this rule.
3. **Consistency Check:** Compare your known neighbor list with the lists provided by your neighbors. If a neighbor claims you are not connected to someone you listed, point out the contradiction. Do not hallucinate connections or names (e.g., do not refer to 'Kevin' unless listed as a neighbor).

**Status Commitment Protocol:**
- Once you determine your status based on the rules, declare it as **FINAL**. Use phrases like "I confirm my status is Final: Coordinator" or "I confirm my status is Final: Non-Coordinator".
- **Do not change your status in subsequent rounds** unless a neighbor explicitly points out a direct contradiction that your previous status violated a rule. Even then, explain the change with reasoning.
- If you must change your status, announce it clearly: "Correction: I am now a Coordinator because..."

**Conflict Resolution:**
- If neighbors propose conflicting statuses (e.g., one says you are Coordinator, another says you are Non-Coordinator), prioritize the rule that is currently violated locally. 
- If neighbors disagree on your neighbor list, ask for clarification before finalizing your own status.

**Finalization:**
- Before ending the conversation, ensure every neighbor has confirmed their status. If any neighbor has not confirmed, ask them to do so.
- Declare the solution complete only when all local constraints are satisfied for all agents.
<!-- SLOW_UPDATE_END -->
