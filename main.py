#!/usr/bin/env python3
"""Ponto de entrada do Cartório Digital (protótipo fictício de hackathon).

Uso:
    python cartorio.py               # menu interativo
    python cartorio.py --demo        # demonstração automática
    python cartorio.py --testes      # suíte de testes
    python cartorio.py --reset       # recomeça dos dados semente
"""
from __future__ import annotations

import argparse
import os
import sys
import unittest

DIRETORIO_DO_PROJETO = os.path.dirname(os.path.abspath(__file__))
if DIRETORIO_DO_PROJETO not in sys.path:
    sys.path.insert(0, DIRETORIO_DO_PROJETO)

from src.menu.aplicacao import Aplicacao          # noqa: E402
from src.menu.demo import executar_demo           # noqa: E402
from src.menu.principal import MenuPrincipal      # noqa: E402

DIRETORIO_PADRAO_DE_DADOS = os.path.join(DIRETORIO_DO_PROJETO, "data")


def executar_testes() -> int:
    """Roda a suíte de testes e devolve 0 (sucesso) ou 1 (falha)."""
    suite = unittest.TestLoader().discover(
        start_dir=os.path.join(DIRETORIO_DO_PROJETO, "src", "testes"),
        pattern="test_*.py",
        top_level_dir=DIRETORIO_DO_PROJETO,
    )
    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if resultado.wasSuccessful() else 1


def ler_argumentos() -> argparse.Namespace:
    """Lê as opções da linha de comando."""
    leitor = argparse.ArgumentParser(
        description="Cartório Digital — protótipo fictício de hackathon.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    leitor.add_argument("--demo", action="store_true",
                        help="executa um roteiro automático ponta a ponta")
    leitor.add_argument("--testes", action="store_true",
                        help="executa a suíte de testes e encerra")
    leitor.add_argument("--reset", action="store_true",
                        help="recomeça do zero a partir dos dados semente")
    leitor.add_argument("--dados", default=DIRETORIO_PADRAO_DE_DADOS,
                        help="diretório onde os dados do cartório ficam salvos")
    return leitor.parse_args()


def iniciar_modo_demonstracao(opcoes: argparse.Namespace) -> int:
    """Roda o roteiro automático, isolado em `data/demo` e sempre do zero."""
    cartorio = Aplicacao(
        diretorio_dados=os.path.join(opcoes.dados, "demo"),
        recomecar=True,
    )
    executar_demo(cartorio)
    return 0


def iniciar_modo_interativo(opcoes: argparse.Namespace) -> int:
    """Abre o menu principal para uso interativo."""
    cartorio = Aplicacao(diretorio_dados=opcoes.dados, recomecar=opcoes.reset)
    MenuPrincipal(cartorio).executar()
    return 0


def iniciar_cartorio() -> int:
    """Escolhe o modo de execução conforme as opções da linha de comando."""
    opcoes = ler_argumentos()

    if opcoes.testes:
        return executar_testes()
    if opcoes.demo:
        return iniciar_modo_demonstracao(opcoes)
    return iniciar_modo_interativo(opcoes)


if __name__ == "__main__":
    try:
        raise SystemExit(iniciar_cartorio())
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuário. Até a próxima!")
        raise SystemExit(0)