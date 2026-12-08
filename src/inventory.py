"""Persistência e regras de negócio do estoque de doações."""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.environ.get("ONG_DATABASE", ROOT / "data" / "ong_estoque.db"))
CATEGORIES = (
    "Alimentos",
    "Roupas",
    "Higiene",
    "Material escolar",
    "Brinquedos",
    "Outros",
)


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        try:
            return bool(super().__exit__(exc_type, exc, traceback))
        finally:
            self.close()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10, factory=ClosingConnection)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _today() -> date:
    return date.today()


def initialize_database() -> None:
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                category TEXT NOT NULL,
                unit TEXT NOT NULL,
                min_stock REAL NOT NULL DEFAULT 0 CHECK (min_stock >= 0),
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS donors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                contact TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS stock_lots (
                id INTEGER PRIMARY KEY,
                product_id INTEGER NOT NULL REFERENCES products(id),
                donor_id INTEGER REFERENCES donors(id),
                received_at TEXT NOT NULL,
                expires_at TEXT,
                initial_quantity REAL NOT NULL CHECK (initial_quantity > 0),
                remaining_quantity REAL NOT NULL CHECK (remaining_quantity >= 0)
            );
            CREATE TABLE IF NOT EXISTS movements (
                id INTEGER PRIMARY KEY,
                product_id INTEGER NOT NULL REFERENCES products(id),
                kind TEXT NOT NULL CHECK (kind IN ('entrada', 'saida')),
                quantity REAL NOT NULL CHECK (quantity > 0),
                donor_id INTEGER REFERENCES donors(id),
                recipient TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS movement_lots (
                movement_id INTEGER NOT NULL REFERENCES movements(id),
                lot_id INTEGER NOT NULL REFERENCES stock_lots(id),
                quantity REAL NOT NULL CHECK (quantity > 0),
                PRIMARY KEY (movement_id, lot_id)
            );
            CREATE INDEX IF NOT EXISTS idx_lots_product_expiry
                ON stock_lots(product_id, expires_at, received_at);
            CREATE INDEX IF NOT EXISTS idx_movements_created
                ON movements(created_at);
            """
        )


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _available_quantity(db: sqlite3.Connection, product_id: int) -> float:
    today = _today().isoformat()
    row = db.execute(
        """
        SELECT COALESCE(SUM(remaining_quantity), 0) AS quantity
        FROM stock_lots
        WHERE product_id = ? AND (expires_at IS NULL OR expires_at >= ?)
        """,
        (product_id, today),
    ).fetchone()
    return float(row["quantity"])


def list_products(search: str = "") -> list[dict[str, Any]]:
    today = _today().isoformat()
    with connect() as db:
        rows = db.execute(
            """
            SELECT p.*,
                COALESCE(SUM(CASE
                    WHEN l.expires_at IS NULL OR l.expires_at >= ?
                    THEN l.remaining_quantity ELSE 0 END), 0) AS available,
                COALESCE(SUM(CASE
                    WHEN l.expires_at < ?
                    THEN l.remaining_quantity ELSE 0 END), 0) AS expired
            FROM products p
            LEFT JOIN stock_lots l ON l.product_id = p.id
            WHERE p.name LIKE ? OR p.category LIKE ?
            GROUP BY p.id
            ORDER BY p.category, p.name
            """,
            (today, today, f"%{search}%", f"%{search}%"),
        ).fetchall()
        return [dict(row) for row in rows]


def create_product(
    name: str, category: str, unit: str, min_stock: float
) -> int:
    name, category, unit = name.strip(), category.strip(), unit.strip()
    if not name or not unit:
        raise ValueError("Informe o nome do produto e sua unidade.")
    if category not in CATEGORIES:
        raise ValueError("Selecione uma categoria válida.")
    if min_stock < 0:
        raise ValueError("O estoque mínimo não pode ser negativo.")
    try:
        with connect() as db:
            cursor = db.execute(
                "INSERT INTO products(name, category, unit, min_stock, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, category, unit, min_stock, _now()),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Já existe um produto com esse nome.") from exc


def list_donors() -> list[dict[str, Any]]:
    with connect() as db:
        rows = db.execute("SELECT * FROM donors ORDER BY name").fetchall()
        return [dict(row) for row in rows]


def create_donor(name: str, contact: str = "") -> int:
    name = name.strip()
    if not name:
        raise ValueError("Informe o nome do doador.")
    try:
        with connect() as db:
            cursor = db.execute(
                "INSERT INTO donors(name, contact, created_at) VALUES (?, ?, ?)",
                (name, contact.strip(), _now()),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Já existe um doador com esse nome.") from exc


def record_movement(
    product_id: int,
    kind: str,
    quantity: float,
    donor_id: int | None = None,
    expires_at: str | None = None,
    recipient: str = "",
    notes: str = "",
) -> int:
    if kind not in ("entrada", "saida"):
        raise ValueError("Tipo de movimentação inválido.")
    if quantity <= 0:
        raise ValueError("A quantidade deve ser maior que zero.")
    if expires_at:
        try:
            expiry = date.fromisoformat(expires_at)
        except ValueError as exc:
            raise ValueError("Informe uma data de validade válida.") from exc
        if expiry < _today():
            raise ValueError("A validade informada já passou.")

    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone() is None:
            raise ValueError("Produto não encontrado.")
        if donor_id is not None and db.execute(
            "SELECT 1 FROM donors WHERE id = ?", (donor_id,)
        ).fetchone() is None:
            raise ValueError("Doador não encontrado.")

        if kind == "saida":
            today = _today().isoformat()
            lots = db.execute(
                """
                SELECT id, remaining_quantity FROM stock_lots
                WHERE product_id = ? AND remaining_quantity > 0
                    AND (expires_at IS NULL OR expires_at >= ?)
                ORDER BY expires_at IS NULL, expires_at, received_at, id
                """,
                (product_id, today),
            ).fetchall()
            available = sum(float(lot["remaining_quantity"]) for lot in lots)
            if quantity > available:
                raise ValueError(
                    f"Estoque disponível insuficiente. Disponível: {available:g}."
                )

        cursor = db.execute(
            """
            INSERT INTO movements
                (product_id, kind, quantity, donor_id, recipient, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                kind,
                quantity,
                donor_id if kind == "entrada" else None,
                recipient.strip() if kind == "saida" else "",
                notes.strip(),
                _now(),
            ),
        )
        movement_id = int(cursor.lastrowid)

        if kind == "entrada":
            lot = db.execute(
                """
                INSERT INTO stock_lots
                    (product_id, donor_id, received_at, expires_at,
                    initial_quantity, remaining_quantity)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    donor_id,
                    _today().isoformat(),
                    expires_at or None,
                    quantity,
                    quantity,
                ),
            )
            db.execute(
                "INSERT INTO movement_lots(movement_id, lot_id, quantity) VALUES (?, ?, ?)",
                (movement_id, int(lot.lastrowid), quantity),
            )
        else:
            remaining = quantity
            for lot in lots:
                taken = min(remaining, float(lot["remaining_quantity"]))
                db.execute(
                    "UPDATE stock_lots SET remaining_quantity = remaining_quantity - ? "
                    "WHERE id = ?",
                    (taken, lot["id"]),
                )
                db.execute(
                    "INSERT INTO movement_lots(movement_id, lot_id, quantity) VALUES (?, ?, ?)",
                    (movement_id, lot["id"], taken),
                )
                remaining -= taken
                if remaining <= 0:
                    break
        return movement_id


def dashboard() -> dict[str, Any]:
    today = _today().isoformat()
    soon = (_today() + timedelta(days=30)).isoformat()
    with connect() as db:
        low_stock = db.execute(
            """
            SELECT p.id, p.name, p.category, p.unit, p.min_stock,
                COALESCE(SUM(CASE
                    WHEN l.expires_at IS NULL OR l.expires_at >= ?
                    THEN l.remaining_quantity ELSE 0 END), 0) AS available
            FROM products p LEFT JOIN stock_lots l ON l.product_id = p.id
            GROUP BY p.id
            HAVING available <= p.min_stock AND p.min_stock > 0
            ORDER BY available, p.name
            """,
            (today,),
        ).fetchall()
        expiring = db.execute(
            """
            SELECT p.name AS product, p.unit, l.remaining_quantity AS quantity,
                l.expires_at AS expires_at, CAST(julianday(l.expires_at) - julianday(?) AS INTEGER)
                    AS days_left
            FROM stock_lots l JOIN products p ON p.id = l.product_id
            WHERE l.remaining_quantity > 0 AND l.expires_at BETWEEN ? AND ?
            ORDER BY l.expires_at, p.name
            """,
            (today, today, soon),
        ).fetchall()
        expired = db.execute(
            """
            SELECT p.name AS product, p.unit, l.remaining_quantity AS quantity,
                l.expires_at AS expires_at
            FROM stock_lots l JOIN products p ON p.id = l.product_id
            WHERE l.remaining_quantity > 0 AND l.expires_at < ?
            ORDER BY l.expires_at
            """,
            (today,),
        ).fetchall()
        counts = db.execute(
            """
            SELECT (SELECT COUNT(*) FROM products) AS products,
                (SELECT COUNT(*) FROM donors) AS donors,
                (SELECT COUNT(*) FROM movements WHERE substr(created_at, 1, 10) = ?) AS today
            """,
            (today,),
        ).fetchone()
        return {
            "counts": dict(counts),
            "low_stock": [dict(row) for row in low_stock],
            "expiring": [dict(row) for row in expiring],
            "expired": [dict(row) for row in expired],
            "recent": _list_movements(db, limit=8),
        }


def _list_movements(
    db: sqlite3.Connection, since: str = "", until: str = "", limit: int = 200
) -> list[dict[str, Any]]:
    clauses, values = [], []
    if since:
        clauses.append("substr(m.created_at, 1, 10) >= ?")
        values.append(since)
    if until:
        clauses.append("substr(m.created_at, 1, 10) <= ?")
        values.append(until)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = db.execute(
        f"""
        SELECT m.id, m.kind, m.quantity, m.recipient, m.notes, m.created_at,
            p.name AS product, p.unit, d.name AS donor
        FROM movements m
        JOIN products p ON p.id = m.product_id
        LEFT JOIN donors d ON d.id = m.donor_id
        {where}
        ORDER BY m.id DESC LIMIT ?
        """,
        (*values, limit),
    ).fetchall()
    return [dict(row) for row in rows]


def list_movements(since: str = "", until: str = "") -> list[dict[str, Any]]:
    for value in (since, until):
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Use datas válidas no formato AAAA-MM-DD.") from exc
    with connect() as db:
        return _list_movements(db, since, until)
