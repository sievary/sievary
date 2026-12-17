"""Compare NetworkX components with reachability on every small directed edge set."""

from itertools import permutations
import json

import networkx as nx


def reference(nodes, edges, directed):
    reachable = [{u} for u in nodes]
    for u, v in edges:
        reachable[u].add(v)
        if not directed:
            reachable[v].add(u)
    for middle in nodes:
        for row in reachable:
            if middle in row:
                row.update(reachable[middle])
    groups = {tuple(v for v in nodes if v in reachable[u] and u in reachable[v]) for u in nodes}
    return sorted(groups)


def run():
    edge_sets = calls = mismatches = 0
    examples = []
    for size in range(1, 5):
        nodes = range(size)
        possible = list(permutations(nodes, 2))
        for mask in range(1 << len(possible)):
            edges = [edge for i, edge in enumerate(possible) if mask & (1 << i)]
            edge_sets += 1
            weak = reference(nodes, edges, directed=False)
            strong = reference(nodes, edges, directed=True)
            for graph_type in (nx.Graph, nx.MultiGraph, nx.DiGraph, nx.MultiDiGraph):
                graph = graph_type()
                graph.add_nodes_from(nodes)
                graph.add_edges_from(edges)
                if graph.is_multigraph():
                    graph.add_edges_from(reversed(edges))
                    graph.add_edges_from((u, u) for u in nodes)
                checks = [(nx.connected_components, weak)]
                if graph.is_directed():
                    checks = [(nx.weakly_connected_components, weak), (nx.strongly_connected_components, strong)]
                for function, expected in checks:
                    calls += 1
                    try:
                        actual = sorted(tuple(sorted(component)) for component in function(graph))
                    except Exception as exc:
                        actual = f"{type(exc).__name__}: {exc}"
                    if actual != expected:
                        mismatches += 1
                        if len(examples) < 10:
                            examples.append({"nodes": size, "edges": edges, "graph": graph_type.__name__,
                                             "function": function.__name__, "expected": expected, "actual": actual})
    return {"networkx": nx.__version__, "edge_sets": edge_sets, "calls": calls,
            "mismatches": mismatches, "first_mismatches": examples}


if __name__ == "__main__":
    result = run()
    print(json.dumps(result))
    raise SystemExit(int(bool(result["mismatches"])))
