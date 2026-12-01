"""Helpers de I/O em texto puro (stdlib), sem dependências externas."""
from __future__ import annotations

import textwrap
from decimal import Decimal, InvalidOperation

from src.nucleo.erros import ErroCartorio
from src.nucleo.utilitarios import dec

LARGURA = 96


def linha(caractere="─", n=LARGURA):
    print(caractere * n)


def titulo(texto):
    print()
    linha("═")
    print(texto.upper())
    linha("═")


def subtitulo(texto):
    print()
    print(f"── {texto}")
    linha("─", min(LARGURA, max(20, len(texto) + 4)))


def paragrafo(texto, largura=LARGURA):
    for trecho in str(texto).split("\n"):
        print(textwrap.fill(trecho, largura) if trecho else "")


def tabela(cabecalhos, linhas):
    linhas = [["" if c is None else str(c) for c in l] for l in linhas]
    if not linhas:
        print("(vazio)")
        return
    colunas = len(cabecalhos)
    linhas = [l + [""] * (colunas - len(l)) if len(l) < colunas else l[:colunas] for l in linhas]
    larguras = [max(len(str(cabecalhos[i])), *(len(l[i]) for l in linhas)) for i in range(colunas)]
    print(" | ".join(str(cabecalhos[i]).ljust(larguras[i]) for i in range(colunas)))
    print("-+-".join("-" * larguras[i] for i in range(colunas)))
    for l in linhas:
        print(" | ".join(l[i].ljust(larguras[i]) for i in range(colunas)))


def ok(msg): print(f"[ok] {msg}")
def aviso(msg): print(f"[!] {msg}")
def erro(msg): print(f"[X] {msg}")


def ler_texto(rotulo, padrao=None, obrigatorio=True):
    sufixo = f" [{padrao}]" if padrao is not None else ""
    while True:
        valor = input(f"{rotulo}{sufixo}: ").strip()
        if not valor and padrao is not None:
            return str(padrao)
        if valor or not obrigatorio:
            return valor
        aviso("campo obrigatório")


def ler_int(rotulo, padrao=None, minimo=None, maximo=None):
    while True:
        valor = ler_texto(rotulo, padrao)
        try:
            numero = int(valor)
        except ValueError:
            erro("informe um número inteiro")
            continue
        if (minimo is not None and numero < minimo) or (maximo is not None and numero > maximo):
            erro(f"valor fora do intervalo [{minimo}, {maximo}]")
            continue
        return numero


def ler_decimal(rotulo, padrao=None) -> Decimal:
    while True:
        valor = ler_texto(rotulo, padrao)
        try:
            return dec(valor)
        except (InvalidOperation, ValueError):
            erro("informe um número (ex.: 33.34)")


def sim_nao(rotulo, padrao=False):
    valor = ler_texto(f"{rotulo} (s/n)", "s" if padrao else "n").lower()
    return valor.startswith("s")


def menu(rotulo, opcoes):
    """opcoes: lista de (chave, descrição). Devolve a chave escolhida."""
    subtitulo(rotulo)
    for chave, descricao in opcoes:
        print(f"  {chave:>2}. {descricao}")
    return ler_texto("opção", "0")


def escolher(rotulo, itens):
    """itens: lista de (id, descrição). Devolve o id ou None."""
    if not itens:
        aviso("nada disponível")
        return None
    subtitulo(rotulo)
    for indice, (identificador, descricao) in enumerate(itens, start=1):
        print(f"  {indice:>2}. {descricao}  ({identificador})")
    escolha = ler_int("número (0 cancela)", 0)
    if escolha <= 0 or escolha > len(itens):
        return None
    return itens[escolha - 1][0]


def pausar():
    try:
        input("\n[enter para continuar]")
    except EOFError:
        pass


def executar(fn, *args, **kwargs):
    """Chama um serviço e traduz erros de negócio em mensagem legível."""
    try:
        return True, fn(*args, **kwargs)
    except ErroCartorio as exc:
        erro(str(exc))
        return False, None