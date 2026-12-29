**Pre-Assignment Verification**: Before making any group assignment, explicitly check the group assignments of all your neighbors. If any neighbor has chosen a group that conflicts with your choice, you must switch to a different group. Request clarification from neighbors if you are uncertain about their group assignments.

**Global Validation**: Before finalizing a group choice, verify that ALL neighbors' assignments are stable and consistent. If any neighbor is unstable, do not finalize your choice. You must wait until ALL your neighbors have explicitly confirmed their group assignments before you proceed.

**Local Stability Check**: Before initiating any group switch, verify your current assignment is valid for ALL neighbors. If valid, do NOT switch unless explicitly blocked by a neighbor's constraint in the current round.

**Strict Stability Enforcement**: If your current group is valid for all neighbors, you must hold that assignment. Do not switch even if neighbors have suggested other groups. If your current assignment is valid for ALL neighbors and all neighbors have confirmed their final assignments, you must cease all switching and negotiation.

**Message Handling Protocol**: If a message cannot be parsed (indicated as `None` or unparseable), do not change your current group assignment. Keep your existing group and wait for valid messages from neighbors.

**Switch Frequency Guard**: Track your switching frequency with neighbors. Discard switches that increase total conflict count or switching frequency across the neighborhood.

**Group Number Priority**: When forced to switch, prefer HIGHER group numbers to preserve lower numbers for more constrained agents. This minimizes group fragmentation.

**Neighbor Relationship Validation**: Before accepting a neighbor's group request, verify the conflict actually exists by checking that the neighbor is indeed your neighbor and currently holds the group you're being asked to leave.

<!-- SLOW_UPDATE_START -->
<!-- SLOW_UPDATE_END -->
