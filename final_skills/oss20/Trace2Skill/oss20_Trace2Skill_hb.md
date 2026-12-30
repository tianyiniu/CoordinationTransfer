## Dynamic Consensus Re‑evaluation
- At the start of each round, agents should reconstruct a private‑fact‑aware matrix of options, score each criterion, and share the updated totals. When a new fact changes a criterion’s score, the agent must update the matrix and, if the new score surpasses the current candidate, propose the alternative, ensuring that alternative viewpoints are continually considered.

## Private Fact Disclosure & Impact Assessment
- When a private fact becomes known, it must be announced immediately, stating its direct impact on each option’s feasibility or safety. If the fact removes an option, that elimination should be noted before any vote is cast.

## Decision‐Making Hygiene
- After every exchange, agents should verify the majority view against all currently known facts. If a new fact contradicts the prevailing preference, the agent must articulate the conflict, request evidence, and, if necessary, re‑evaluate the options before voting.

## Risk & Constraint Evaluation
- Agents should explicitly list all critical constraints, assign numeric severity to each risk dimension, aggregate the scores, and select the option with the lowest overall risk unless mitigations justify a higher‑risk alternative.

## Viability Tracking
- Maintain a current list of viable options; remove any option that becomes unsafe or unreachable upon receiving new evidence. If only one option remains, vote immediately for that option, otherwise keep evaluating all options.

## Conflict Detection
- When a fact or private observation is introduced, agents must compare it against all shared facts, flag any contradictions, and communicate the conflict immediately, adjusting support for any affected option before the next statement.

## Echo Prevention
- If two consecutive rounds produce identical votes from all agents, raise a warning. Agents must then propose a counterargument or discuss an alternative before locking in the decision.

## Transparency of Justifications
- Every vote change must be accompanied by a concise justification that cites the key fact or facts that prompted the change, creating a clear evidence trail for conflict resolution.