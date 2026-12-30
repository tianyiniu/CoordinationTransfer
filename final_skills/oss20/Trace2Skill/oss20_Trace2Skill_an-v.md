## YesHasNoNeighborCheck
- If a node’s decided status is `Yes`, it must confirm that at least one of its adjacent nodes has a status of `No`. If no such `No` neighbour exists, the node must change its status to `No`. This preserves the requirement that every coordinator has at least one non‑coordinator neighbour.

## StrictAnswerFormat
- When a node has decided on its final status, it must send a message containing exactly the word `Yes` or `No` in uppercase, with no additional characters, whitespace, or quotation marks. If the message does not match this exact syntax, the node must discard it and generate a new message until compliance is achieved.

## NoNeighborToYesRule
- After collecting neighbour statuses, if a node’s final status is `No` and at least one neighbour is also `No`, the node must compare its identifier with those of its No‑neighbours. If its identifier is greater than all No‑neighbour identifiers, it should change its status to `Yes`; otherwise it remains `No`. This rule ensures that the set of `No` nodes is independent by eliminating conflicting `No` pairs.

## ProvisionalYesRule
- Initially, each node will assume a provisional status: if it has at least one neighbour with a lexicographically larger identifier, it marks itself as provisional `Yes`; otherwise it marks itself provisional `No`. This guarantees that for every edge one endpoint will initially be a provisional `Yes`.

## PruneRedundantYesNodes
- After provisional statuses are exchanged, any node that is provisional `Yes` and finds that every neighbour is also provisional `Yes` must change its status to provisional `No`. This step repeats until no such node exists, ensuring that each remaining `Yes` node has at least one adjacent `No` node.

## UncoveredEdgeResolutionRule
- If at any point an edge connects two nodes that are both `No`, the node with the lexicographically smaller identifier changes its status to `Yes`. After this change, the node immediately broadcasts its new status so that the other end can update accordingly. This resolves uncovered edges and maintains coverage.

## WaitForFinalNeighborConsensus
- A node must refrain from finalising its status as `No` or from toggling its choice until it has received final status messages from all of its neighbours within the current round. This guarantees that decisions are based on a full view of the neighbourhood.

## ContinuousStatusPropagation
- Whenever a node changes its status, it immediately re‑broadcasts the new status to all neighbours. Upon receiving such an update, each neighbour re‑evaluates its own provisional status and the coverage of its incident edges, possibly triggering additional changes. This continuous re‑evaluation keeps the system consistent as messages flow.

## FinalOutputConsistencyCheck
- Before transmitting its final answer, a node verifies that its own status complies with the `StrictAnswerFormat` rule and with all constraint checks (independence, coverage, and neighbour rule). The message must be sent as a single line containing only `Yes` or `No`; any deviation causes the node to regenerate the message.

## MaxRoundsLimit
- No node may send more than five status messages in total. Once a node has reached five deliveries, it must stop sending further messages and must complete its final decision based on the information it has collected up to that point.