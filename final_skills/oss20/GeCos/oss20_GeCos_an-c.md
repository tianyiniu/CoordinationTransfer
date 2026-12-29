COORDINATION RULES
1. Each agent immediately broadcasts its unique identifier to every neighbor in the first synchronous round.
2. Upon receiving identifier messages from all neighbors, an agent stores the complete set of neighbor identifiers; if any neighbor is missing, it will retry after the next round.
3. With the full identifier set, an agent sorts all identifiers—including its own—lexicographically, counts how many neighbors have identifiers strictly smaller than its own, and sets its provisional group to one plus that count.
4. Every agent then transmits its provisional group number to all neighbors; when a neighbor has received all group numbers, it verifies none match its own and, if a conflict is found, it increments its group until all adjacent groups differ, staying within Δ+1 colors.
5. Finally, each agent declares its chosen group and, if desired, sends a confirmation; the exchange finishes after five synchronous rounds, ensuring a proper coloring for the whole graph.
