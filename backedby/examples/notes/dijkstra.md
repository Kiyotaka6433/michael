# Dijkstra's algorithm

Dijkstra's algorithm finds the shortest paths from one vertex to all others in a weighted graph.
It was conceived by computer scientist Edsger W. Dijkstra in 1956 and published three years later.
The algorithm requires that all edge weights are non-negative. With a binary heap it runs in O((V + E) log V) time.

## Negative edges

With negative edge weights the algorithm can return wrong distances, because a vertex is never
revisited once its distance is final. The Bellman-Ford algorithm handles negative weights, at the cost of O(VE) time.
