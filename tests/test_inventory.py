import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from src import inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.path_patch = patch.object(inventory, "DB_PATH", self.db_path)
        self.path_patch.start()
        inventory.initialize_database()
        self.product_id = inventory.create_product("Arroz", "Alimentos", "kg", 5)

    def tearDown(self):
        self.path_patch.stop()
        self.temp_dir.cleanup()

    def test_incoming_donation_updates_available_stock_and_donor(self):
        donor_id = inventory.create_donor("Doador local")
        inventory.record_movement(
            self.product_id, "entrada", 12, donor_id=donor_id, expires_at="2099-12-31"
        )
        product = inventory.list_products()[0]
        self.assertEqual(product["available"], 12)
        self.assertEqual(inventory.list_movements()[0]["donor"], "Doador local")

    def test_outgoing_uses_earliest_expiring_lot_first(self):
        inventory.record_movement(self.product_id, "entrada", 4, expires_at="2099-01-01")
        inventory.record_movement(self.product_id, "entrada", 8, expires_at="2099-12-31")
        inventory.record_movement(self.product_id, "saida", 5, recipient="Atividade")
        self.assertEqual(inventory.list_products()[0]["available"], 7)
        with inventory.connect() as db:
            lots = db.execute(
                "SELECT expires_at, remaining_quantity FROM stock_lots ORDER BY expires_at"
            ).fetchall()
        self.assertEqual([row["remaining_quantity"] for row in lots], [0, 7])

    def test_outgoing_cannot_exceed_available_stock(self):
        inventory.record_movement(self.product_id, "entrada", 2, expires_at="2099-12-31")
        with self.assertRaisesRegex(ValueError, "insuficiente"):
            inventory.record_movement(self.product_id, "saida", 3)
        self.assertEqual(len(inventory.list_movements()), 1)

    def test_expired_lots_do_not_count_as_available(self):
        inventory.record_movement(self.product_id, "entrada", 6, expires_at="2099-01-01")
        with patch.object(inventory, "_today", return_value=date(2099, 2, 1)):
            self.assertEqual(inventory.list_products()[0]["available"], 0)
            with self.assertRaisesRegex(ValueError, "insuficiente"):
                inventory.record_movement(self.product_id, "saida", 1)

    def test_duplicate_product_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Já existe"):
            inventory.create_product("arroz", "Alimentos", "kg", 2)


if __name__ == "__main__":
    unittest.main()
