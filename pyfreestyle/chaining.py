"""Topological chaining for extracted feature edges."""

from __future__ import annotations

from dataclasses import dataclass

from .features import FeatureEdge
from .mesh import EdgeKey


@dataclass(frozen=True)
class Chain:
    edge_keys: tuple[EdgeKey, ...]
    vertex_indices: tuple[int, ...]
    kinds: frozenset[str]

    @property
    def closed(self) -> bool:
        return len(self.vertex_indices) > 2 and self.vertex_indices[0] == self.vertex_indices[-1]


def _other_vertex(edge: FeatureEdge, vertex: int) -> int:
    a, b = edge.vertices
    return b if a == vertex else a


def _build_loop(
    start_key: EdgeKey,
    start_vertex: int,
    edges_by_key: dict[EdgeKey, FeatureEdge],
    adjacency: dict[int, list[EdgeKey]],
    visited: set[EdgeKey],
) -> Chain:
    edge_keys: list[EdgeKey] = []
    vertex_indices: list[int] = [start_vertex]
    kinds: set[str] = set()

    current_key = start_key
    current_vertex = start_vertex

    while True:
        edge = edges_by_key[current_key]
        visited.add(current_key)
        edge_keys.append(current_key)
        kinds.update(edge.kinds)

        next_vertex = _other_vertex(edge, current_vertex)
        vertex_indices.append(next_vertex)

        if next_vertex == start_vertex:
            break

        candidates = [
            key
            for key in adjacency[next_vertex]
            if key != current_key and key not in visited
        ]
        if not candidates:
            break

        current_vertex = next_vertex
        current_key = sorted(candidates)[0]

    return Chain(tuple(edge_keys), tuple(vertex_indices), frozenset(kinds))


def _build_path(
    start_key: EdgeKey,
    start_vertex: int,
    edges_by_key: dict[EdgeKey, FeatureEdge],
    adjacency: dict[int, list[EdgeKey]],
    visited: set[EdgeKey],
) -> Chain:
    edge_keys: list[EdgeKey] = []
    vertex_indices: list[int] = [start_vertex]
    kinds: set[str] = set()

    current_key = start_key
    current_vertex = start_vertex

    while True:
        edge = edges_by_key[current_key]
        visited.add(current_key)
        edge_keys.append(current_key)
        kinds.update(edge.kinds)

        next_vertex = _other_vertex(edge, current_vertex)
        vertex_indices.append(next_vertex)

        candidates = [
            key
            for key in adjacency[next_vertex]
            if key != current_key and key not in visited
        ]
        if len(adjacency[next_vertex]) != 2 or not candidates:
            break

        current_vertex = next_vertex
        current_key = sorted(candidates)[0]

    return Chain(tuple(edge_keys), tuple(vertex_indices), frozenset(kinds))


def chain_feature_edges(feature_edges: list[FeatureEdge]) -> list[Chain]:
    if not feature_edges:
        return []

    edges_by_key = {edge.key: edge for edge in feature_edges}
    adjacency: dict[int, list[EdgeKey]] = {}
    for edge in feature_edges:
        a, b = edge.vertices
        adjacency.setdefault(a, []).append(edge.key)
        adjacency.setdefault(b, []).append(edge.key)

    visited: set[EdgeKey] = set()
    chains: list[Chain] = []

    endpoints = sorted(vertex for vertex, keys in adjacency.items() if len(keys) != 2)
    for vertex in endpoints:
        for edge_key in sorted(adjacency[vertex]):
            if edge_key in visited:
                continue
            chains.append(_build_path(edge_key, vertex, edges_by_key, adjacency, visited))

    for edge_key in sorted(edges_by_key):
        if edge_key in visited:
            continue
        edge = edges_by_key[edge_key]
        chains.append(_build_loop(edge_key, edge.vertices[0], edges_by_key, adjacency, visited))

    return chains
