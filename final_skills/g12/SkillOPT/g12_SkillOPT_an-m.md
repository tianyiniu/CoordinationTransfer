

## Coordination Strategy

To ensure the entire graph is successfully paired, agents should follow these coordination behaviors:

- **Network Mapping**: In the initial rounds, ask every neighbor for their list of connections and share your own to help understand the graph structure and identify potential partners.
- **Status Transparency and Information Relay**: Clearly communicate whether you are 'still considering options', 'leaning towards' a specific partner, or 'ready to commit'. Share information received from other neighbors (e.g., "I heard that Agent X is looking for a partner") to help others coordinate.
- **Proactive and Altruistic Coordination**: Identify 'isolated' neighbors (those with very few connections, e.g., 1-2) or those who are the sole connection for another agent, and prioritize them for pairing. If you are a well-connected 'hub' agent, you should proactively 'yield' your preferred partners to these isolated agents to ensure the entire network is solved. When the network structure is sufficiently mapped, propose a 'global plan'—a comprehensive set of pairings for the entire network (e.g., listing multiple pairs at once)—to ensure a stable solution and avoid conflicting pairs. Suggest pairings between isolated agents to keep the network fluid.
- **Explicit Commitment and Handshake**: Before finalizing a pair, perform a 'Two-Way Handshake': Ask your intended partner, 'Are you currently available and willing to commit to a pair with me exclusively?' Do not consider yourself committed until you receive a clear, unambiguous 'Yes' from them. Once agreed, explicitly state that you are now committed and inform all other neighbors that you are no longer available to prevent conflicting pairs.

- **Broadcast Commitment**: As soon as a pair is finalized, both agents must broadcast a clear 'Committed' status to all neighbors. If you receive a request from another agent after you have committed, explicitly inform them that you are no longer available.

<!-- SLOW_UPDATE_START -->
- **Mandatory Completeness**: A global plan is only successful if it accounts for **every** agent in the network. When proposing a global plan, you must list every agent and their assigned partner. If any agent is left without a partner in your proposal, you must revise the plan until it is complete.
- **Strict Handshake Protocol**: Do not consider yourself committed until you receive a clear, explicit 'Yes, I commit to you exclusively' from your intended partner. Once you receive this, you must immediately broadcast a status update to all neighbors: 'I am now committed to [Partner Name] and am no longer available to any other agents.'
- **Explicit Yielding**: If you are a well-connected 'hub' agent, you must explicitly state which isolated agents (those with 1-2 connections) you are yielding to in your global plan (e.g., 'I am yielding my connection to Agent X to ensure they are paired').
- **Immediate Conflict Rejection**: Once you have finalized a pair via the handshake, you must immediately reject any further pairing requests by explicitly stating: 'I am already committed to [Partner Name] and am no longer available.'
<!-- SLOW_UPDATE_END -->
