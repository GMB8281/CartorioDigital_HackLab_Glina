#!/usr/bin/env python3
"""Ponto de entrada do Cartório Digital (protótipo fictício de hackathon)."""
from __future__ import annotations

import argparse
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.abspath(__file__))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from src.menu.aplicacao import Aplicacao          # noqa: E402
from src.menu.demo import executar_demo           # noqa: E402
from src.menu.principal import MenuPrincipal      # noqa: E402


def rodar_testes() -> int:
    suite = unittest.TestLoader().discover(
        start_dir=os.path.join(RAIZ, "src", "testes"), pattern="test_*.py", top_level_dir=RAIZ
    )
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if resultado.wasSuccessful() else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Cartório Digital — protótipo fictício")
    parser.add_argument("--demo", action="store_true", help="roteiro automático ponta a ponta")
    parser.add_argument("--testes", action="store_true", help="executa a suíte de testes")
    parser.add_argument("--reset", action="store_true", help="recomeça do zero (sementes)")
    parser.add_argument("--dados", default=os.path.join(RAIZ, "data"), help="diretório de dados")
    args = parser.parse_args()

    if args.testes:
        return rodar_testes()

    if args.demo:
        app = Aplicacao(diretorio_dados=os.path.join(args.dados, "demo"), recomecar=True)
        executar_demo(app)
        return 0

    app = Aplicacao(diretorio_dados=args.dados, recomecar=args.reset)
    MenuPrincipal(app).executar()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuário.")
        raise SystemExit(0)