"""Ponto de entrada executavel do projeto Sabor Express."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.route_optimizer import (
    balanced_batches,
    build_route,
    kmeans,
    load_city,
    nearest_neighbor_order,
)

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
DEPOT = "C3"


def load_orders() -> list[str]:
    with (DATA_DIR / "orders.csv").open(newline="", encoding="utf-8") as file:
        return [row["node"] for row in csv.DictReader(file)]


def create_report(cluster_count: int, orders: list[str]) -> str:
    graph, coordinates = load_city(DATA_DIR)
    if not orders:
        raise ValueError("Informe pelo menos uma entrega.")
    if len(set(orders)) != len(orders):
        raise ValueError("A lista de entregas nao pode conter locais repetidos.")
    if DEPOT in orders:
        raise ValueError(f"O deposito {DEPOT} nao pode ser incluido como entrega.")
    if any(order not in graph for order in orders):
        unknown = sorted(set(orders) - graph.keys())
        raise ValueError(f"Locais inexistentes no mapa: {', '.join(unknown)}.")
    if not 1 <= cluster_count <= len(orders):
        raise ValueError("O numero de entregadores deve ser de 1 ate o total de entregas.")

    clusters = kmeans(orders, coordinates, cluster_count)
    optimized = []
    for cluster in clusters:
        stops, ordering_expanded = nearest_neighbor_order(
            graph, coordinates, DEPOT, cluster
        )
        route = build_route(graph, coordinates, DEPOT, stops)
        optimized.append((stops, route, ordering_expanded))

    baseline = [
        (batch, build_route(graph, coordinates, DEPOT, batch))
        for batch in balanced_batches(orders, cluster_count)
    ]
    optimized_total = sum(route.distance for _, route, _ in optimized)
    baseline_total = sum(route.distance for _, route in baseline)
    distance_change = baseline_total - optimized_total
    percent_change = distance_change / baseline_total * 100 if baseline_total else 0

    lines = [
        "Sabor Express | Rota Inteligente",
        f"Deposito: {DEPOT} | Entregas: {len(orders)} | Entregadores: {cluster_count}",
        "Mapa: grade 5x5; ruas bloqueadas: B2-B3 e D3-D4.",
        "",
    ]
    for index, ((stops, route, ordering_expanded), (baseline_stops, baseline_route)) in enumerate(
        zip(optimized, baseline), start=1
    ):
        lines.extend(
            [
                f"Entregador {index}",
                f"  Zona K-Means / ordem de visita: {', '.join(stops)}",
                f"  Rota A*: {' -> '.join(route.path)}",
                f"  Distancia da rota: {route.distance:.1f} km",
                f"  Vertices expandidos (A*): {route.expanded + ordering_expanded}",
                f"  Referencia em ordem de chegada: {', '.join(baseline_stops)} "
                f"({baseline_route.distance:.1f} km)",
            ]
        )

    lines.extend(
        [
            "",
            "Comparacao para o mesmo numero de entregadores:",
            f"  Referencia: {baseline_total:.1f} km",
            f"  K-Means + vizinho mais proximo + A*: {optimized_total:.1f} km",
            f"  Diferenca (referencia - otimizada): {distance_change:+.1f} km "
            f"({percent_change:+.1f}%)",
            "  Diferenca negativa indica que a referencia percorreu menos distancia.",
        ]
    )
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Agrupa entregas e calcula rotas em um mapa de ruas CSV."
    )
    parser.add_argument(
        "--clusters",
        type=int,
        default=3,
        help="Quantidade de entregadores (padrao: 3).",
    )
    parser.add_argument(
        "--orders",
        help="Nos de entrega separados por virgula, por exemplo: A1,B2,D4.",
    )
    parser.add_argument(
        "--output",
        default="outputs/demo.txt",
        help="Arquivo para salvar a saida (padrao: outputs/demo.txt).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    orders = (
        [node.strip().upper() for node in args.orders.split(",")]
        if args.orders
        else load_orders()
    )
    report = create_report(args.clusters, orders)
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"\nRelatorio salvo em: {output_path}")


if __name__ == "__main__":
    main()
