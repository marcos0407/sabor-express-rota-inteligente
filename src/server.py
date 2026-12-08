"""Servidor HTTP e API local do sistema da ONG."""

from __future__ import annotations

import csv
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from src import inventory

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "SementesEstoque/1.0"

    def _send(
        self, body: bytes, content_type: str, status: int = 200, headers: dict | None = None
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(body, "application/json; charset=utf-8", status)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000:
            raise ValueError("Requisição muito grande.")
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError as exc:
            raise ValueError("Conteúdo JSON inválido.") from exc
        if not isinstance(payload, dict):
            raise ValueError("O conteúdo enviado deve ser um objeto.")
        return payload

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path, query = parsed.path, parse_qs(parsed.query)
        try:
            if path == "/":
                self._static("index.html", "text/html; charset=utf-8")
            elif path == "/styles.css":
                self._static("styles.css", "text/css; charset=utf-8")
            elif path == "/app.js":
                self._static("app.js", "text/javascript; charset=utf-8")
            elif path == "/api/products":
                self._json(inventory.list_products(query.get("q", [""])[0]))
            elif path == "/api/donors":
                self._json(inventory.list_donors())
            elif path == "/api/dashboard":
                self._json(inventory.dashboard())
            elif path == "/api/movements":
                self._json(
                    inventory.list_movements(
                        query.get("since", [""])[0], query.get("until", [""])[0]
                    )
                )
            elif path == "/api/reports.csv":
                self._csv(
                    inventory.list_movements(
                        query.get("since", [""])[0], query.get("until", [""])[0]
                    )
                )
            elif path == "/api/stock.csv":
                self._stock_csv(inventory.list_products())
            else:
                self._json({"error": "Não encontrado."}, 404)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except Exception:
            self.log_error("Falha ao processar GET %s", path)
            self._json({"error": "Erro interno ao consultar os dados."}, 500)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            data = self._read_json()
            if path == "/api/products":
                product_id = inventory.create_product(
                    str(data.get("name", "")),
                    str(data.get("category", "")),
                    str(data.get("unit", "")),
                    self._number(data, "min_stock", default=0),
                )
                self._json({"id": product_id}, 201)
            elif path == "/api/donors":
                donor_id = inventory.create_donor(
                    str(data.get("name", "")), str(data.get("contact", ""))
                )
                self._json({"id": donor_id}, 201)
            elif path == "/api/movements":
                donor_id = data.get("donor_id") or None
                if donor_id is not None:
                    donor_id = int(donor_id)
                expires_at = str(data.get("expires_at", "")).strip() or None
                movement_id = inventory.record_movement(
                    int(data.get("product_id", 0)),
                    str(data.get("kind", "")),
                    self._number(data, "quantity"),
                    donor_id,
                    expires_at,
                    str(data.get("recipient", "")),
                    str(data.get("notes", "")),
                )
                self._json({"id": movement_id}, 201)
            else:
                self._json({"error": "Não encontrado."}, 404)
        except (ValueError, TypeError) as exc:
            self._json({"error": str(exc) or "Confira os dados informados."}, 400)
        except Exception:
            self.log_error("Falha ao processar POST %s", path)
            self._json({"error": "Erro interno ao salvar os dados."}, 500)

    @staticmethod
    def _number(data: dict, key: str, default: float | None = None) -> float:
        try:
            value = float(data[key]) if key in data else default
        except (TypeError, ValueError) as exc:
            raise ValueError("Informe uma quantidade numérica válida.") from exc
        if value is None:
            raise ValueError("Informe a quantidade.")
        return value

    def _static(self, filename: str, content_type: str) -> None:
        body = (STATIC_DIR / filename).read_bytes()
        self._send(body, content_type)

    def _csv(self, movements: list[dict]) -> None:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(
            ["Data", "Tipo", "Produto", "Quantidade", "Unidade", "Doador", "Destino", "Observações"]
        )
        for item in movements:
            writer.writerow(
                [
                    item["created_at"],
                    item["kind"],
                    item["product"],
                    item["quantity"],
                    item["unit"],
                    item["donor"] or "",
                    item["recipient"],
                    item["notes"],
                ]
            )
        self._send(
            output.getvalue().encode("utf-8-sig"),
            "text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="relatorio-doacoes.csv"'},
        )

    def _stock_csv(self, products: list[dict]) -> None:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Produto", "Categoria", "Disponível", "Unidade", "Estoque mínimo", "Vencido"])
        for item in products:
            writer.writerow(
                [
                    item["name"],
                    item["category"],
                    item["available"],
                    item["unit"],
                    item["min_stock"],
                    item["expired"],
                ]
            )
        self._send(
            output.getvalue().encode("utf-8-sig"),
            "text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="relatorio-estoque.csv"'},
        )

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    inventory.initialize_database()
    server = ThreadingHTTPServer((host, port), RequestHandler)
    print(f"Sistema de doações disponível em http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        server.server_close()
