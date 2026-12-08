"""Inicializador do sistema de gestão de doações da ONG."""

from __future__ import annotations

import argparse

from src.server import serve


def main() -> None:
    parser = argparse.ArgumentParser(description="Sistema web de estoque de doações.")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço de escuta.")
    parser.add_argument("--port", type=int, default=8000, help="Porta HTTP.")
    args = parser.parse_args()
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
