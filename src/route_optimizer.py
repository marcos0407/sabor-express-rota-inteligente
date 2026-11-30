"""Graph search, clustering, and route heuristics for the delivery demo."""

from __future__ import annotations

import csv
import heapq
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

Coordinate = tuple[float, float]
Graph = dict[str, dict[str, float]]


@dataclass(frozen=True)
class PathResult:
    path: list[str]
    distance: float
    expanded: int


def load_city(data_dir: Path) -> tuple[Graph, dict[str, Coordinate]]:
    """Load intersections and open roads from CSV files."""
    coordinates: dict[str, Coordinate] = {}
    with (data_dir / "nodes.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            coordinates[row["node"]] = (float(row["x"]), float(row["y"]))

    graph: Graph = {node: {} for node in coordinates}
    with (data_dir / "roads.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["is_open"].strip().lower() != "true":
                continue
            start, end = row["from"], row["to"]
            if start not in graph or end not in graph:
                raise ValueError(f"Rua referencia intersecao desconhecida: {start}-{end}.")
            distance = float(row["distance_km"])
            if distance <= 0:
                raise ValueError(f"A distancia da rua {start}-{end} deve ser positiva.")
            graph[start][end] = distance
            graph[end][start] = distance
    return graph, coordinates


def heuristic(start: str, goal: str, coordinates: dict[str, Coordinate]) -> float:
    """Manhattan lower bound for the orthogonal grid (at least 1 km per step)."""
    x1, y1 = coordinates[start]
    x2, y2 = coordinates[goal]
    return abs(x1 - x2) + abs(y1 - y2)


def astar(
    graph: Graph, coordinates: dict[str, Coordinate], start: str, goal: str
) -> PathResult:
    """Find a minimum-distance road path using A*."""
    if start not in graph or goal not in graph:
        raise ValueError(f"Intersecao desconhecida: {start if start not in graph else goal}.")

    frontier: list[tuple[float, float, str]] = [
        (heuristic(start, goal, coordinates), 0.0, start)
    ]
    previous: dict[str, str | None] = {start: None}
    best_cost = {start: 0.0}
    expanded = 0

    while frontier:
        _, cost, current = heapq.heappop(frontier)
        if cost > best_cost.get(current, math.inf):
            continue
        expanded += 1
        if current == goal:
            path = []
            node: str | None = goal
            while node is not None:
                path.append(node)
                node = previous[node]
            return PathResult(list(reversed(path)), cost, expanded)

        for neighbor, road_cost in graph[current].items():
            candidate = cost + road_cost
            if candidate < best_cost.get(neighbor, math.inf):
                best_cost[neighbor] = candidate
                previous[neighbor] = current
                estimate = candidate + heuristic(neighbor, goal, coordinates)
                heapq.heappush(frontier, (estimate, candidate, neighbor))

    raise ValueError(f"Nao existe caminho entre {start} e {goal}.")


def kmeans(
    points: Sequence[str], coordinates: dict[str, Coordinate], cluster_count: int
) -> list[list[str]]:
    """Deterministic K-Means with farthest-first initialization."""
    if not points:
        raise ValueError("A lista de entregas nao pode estar vazia.")
    if len(set(points)) != len(points):
        raise ValueError("A lista de entregas nao pode conter locais repetidos.")
    if not 1 <= cluster_count <= len(points):
        raise ValueError("O numero de grupos deve estar entre 1 e o numero de entregas.")
    if any(point not in coordinates for point in points):
        raise ValueError("Todas as entregas devem pertencer ao mapa.")

    centers = [coordinates[points[0]]]
    while len(centers) < cluster_count:
        candidate = max(
            (point for point in points if coordinates[point] not in centers),
            key=lambda point: min(
                (coordinates[point][0] - x) ** 2 + (coordinates[point][1] - y) ** 2
                for x, y in centers
            ),
        )
        centers.append(coordinates[candidate])

    labels = [-1] * len(points)
    for _ in range(100):
        new_labels = [
            min(
                range(cluster_count),
                key=lambda index: (
                    (coordinates[point][0] - centers[index][0]) ** 2
                    + (coordinates[point][1] - centers[index][1]) ** 2,
                    index,
                ),
            )
            for point in points
        ]

        counts = [new_labels.count(index) for index in range(cluster_count)]
        for empty in (index for index, count in enumerate(counts) if count == 0):
            movable = [
                index
                for index, label in enumerate(new_labels)
                if counts[label] > 1
            ]
            moved = max(
                movable,
                key=lambda index: (
                    (coordinates[points[index]][0] - centers[new_labels[index]][0]) ** 2
                    + (coordinates[points[index]][1] - centers[new_labels[index]][1]) ** 2
                ),
            )
            counts[new_labels[moved]] -= 1
            new_labels[moved] = empty
            counts[empty] += 1

        new_centers = []
        for index in range(cluster_count):
            members = [
                coordinates[points[position]]
                for position, label in enumerate(new_labels)
                if label == index
            ]
            new_centers.append(
                (
                    sum(point[0] for point in members) / len(members),
                    sum(point[1] for point in members) / len(members),
                )
            )

        if new_labels == labels:
            labels = new_labels
            break
        labels, centers = new_labels, new_centers

    groups = [[] for _ in range(cluster_count)]
    for point, label in zip(points, labels):
        groups[label].append(point)
    return groups


def nearest_neighbor_order(
    graph: Graph,
    coordinates: dict[str, Coordinate],
    start: str,
    stops: Sequence[str],
) -> tuple[list[str], int]:
    remaining = set(stops)
    ordered = []
    current = start
    expanded = 0
    while remaining:
        candidates = {
            stop: astar(graph, coordinates, current, stop) for stop in remaining
        }
        expanded += sum(result.expanded for result in candidates.values())
        next_stop = min(candidates, key=lambda stop: candidates[stop].distance)
        ordered.append(next_stop)
        remaining.remove(next_stop)
        current = next_stop
    return ordered, expanded


def build_route(
    graph: Graph,
    coordinates: dict[str, Coordinate],
    depot: str,
    stops: Sequence[str],
) -> PathResult:
    path = [depot]
    distance = 0.0
    expanded = 0
    current = depot
    for stop in [*stops, depot]:
        segment = astar(graph, coordinates, current, stop)
        path.extend(segment.path[1:])
        distance += segment.distance
        expanded += segment.expanded
        current = stop
    return PathResult(path, distance, expanded)


def balanced_batches(points: Sequence[str], batch_count: int) -> list[list[str]]:
    quotient, remainder = divmod(len(points), batch_count)
    batches = []
    offset = 0
    for index in range(batch_count):
        size = quotient + (1 if index < remainder else 0)
        batches.append(list(points[offset : offset + size]))
        offset += size
    return batches
