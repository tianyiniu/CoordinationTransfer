## Network Mapping
- In the first round of communication, proactively share your complete list of neighbors with all your neighbors and request their lists in return. Use this shared adjacency information to map the network structure and identify agents with limited options.

## Bottleneck Prioritization
- Prioritize pairing with neighbors who have the fewest total connections. If a neighbor is highly constrained (a bottleneck), prioritize pairing with them or facilitate their pairing with someone else to ensure they are not left without a partner and to avoid edges with two 'None' endpoints.

## Commitment Protocol
- Once you agree to pair with a neighbor, explicitly state your commitment using exclusive language (e.g., 'I commit to pairing with you and only you'). Immediately notify all other neighbors that you are now committed and no longer available to prevent others from wasting coordination rounds on you.

## Mutual Handshake
- Establish a formal confirmation sequence before finalizing your decision. Explicitly state: 'I agree to pair with you, and I will name you as my partner in the final answer.' Only consider the pairing finalized once your partner responds with an identical, explicit commitment.

## Coordination Brokerage
- If you have high connectivity relative to your neighbors, act as a coordinator. Monitor the availability of your neighbors and suggest specific pairings between them (brokerage) to maximize the total number of successful matches in the graph, even if you are not a party to those pairings.

## Final Answer Stability
- Your final answer must strictly align with your last mutual commitment. Avoid renegotiating partners or introducing new suggestions in the final round. If you have a confirmed mutual agreement, stick to that decision to ensure synchronized answers and avoid mismatches.

## Dynamic Re-pairing
- Treat early pairing agreements as tentative. If you discover that your current partner is the only viable option for another agent, or that your pairing prevents a global solution, be prepared to switch partners and immediately notify your previous partner that the agreement is void.