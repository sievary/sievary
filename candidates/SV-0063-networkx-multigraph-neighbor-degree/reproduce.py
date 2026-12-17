from fractions import Fraction
import json
import networkx as nx

# (u, v, weight) for each edge, parallel edges included; node 0 is the source.
edges = [(0, 1, 4), (0, 1, 1), (0, 2, 2)]

def reference(edges, i):  # (1/s_i) * sum_j w_ij k_j, from the edge list alone
    degree = {}
    for u, v, _ in edges:
        degree[u] = degree.get(u, 0) + 1
        degree[v] = degree.get(v, 0) + 1
    s_i = sum(w for u, v, w in edges if i in (u, v))
    total = sum(w * degree[v if u == i else u] for u, v, w in edges if i in (u, v))
    return Fraction(total, s_i)

G = nx.MultiGraph()
for u, v, w in edges:
    G.add_edge(u, v, weight=w)
expected = float(reference(edges, 0))
observed = float(nx.average_neighbor_degree(G, nodes=[0], weight="weight")[0])
print("SIEVARY_RESULT", json.dumps({
    "bug_present": observed != expected, "observed": repr(observed), "expected": repr(expected),
    "detail": "Documented weighted average (1/s_i) * sum w_ij k_j computed exactly from the edge list.",
}))
