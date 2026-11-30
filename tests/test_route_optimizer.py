import unittest
from pathlib import Path

from rota_inteligente_delivery import create_report
from src.route_optimizer import astar, kmeans, load_city

ROOT = Path(__file__).resolve().parents[1]


class RouteOptimizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.coordinates = load_city(ROOT / "data")

    def test_astar_routes_around_closed_street(self):
        result = astar(self.graph, self.coordinates, "B2", "B3")
        self.assertGreater(len(result.path), 2)
        self.assertNotIn("B3", self.graph["B2"])
        self.assertAlmostEqual(
            result.distance,
            sum(
                self.graph[start][end]
                for start, end in zip(result.path, result.path[1:])
            ),
        )

    def test_kmeans_assigns_each_delivery_once(self):
        orders = ["A1", "A4", "B2", "B5", "C1", "C5", "D2", "D4", "E1", "E5"]
        groups = kmeans(orders, self.coordinates, 3)
        self.assertEqual(len(groups), 3)
        self.assertTrue(all(groups))
        self.assertCountEqual([point for group in groups for point in group], orders)

    def test_kmeans_rejects_too_many_clusters(self):
        with self.assertRaises(ValueError):
            kmeans(["A1"], self.coordinates, 2)

    def test_report_contains_comparison_and_route(self):
        report = create_report(2, ["A1", "B2", "D4", "E5"])
        self.assertIn("Comparacao para o mesmo numero de entregadores", report)
        self.assertIn("Rota A*", report)
        self.assertIn("km", report)


if __name__ == "__main__":
    unittest.main()
