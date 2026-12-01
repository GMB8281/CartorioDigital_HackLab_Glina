"""Penalidade fictícia declarativa: presets + mini-interpretador seguro (sem eval)."""
from __future__ import annotations

import ast
from decimal import Decimal

from src.nucleo.erros import ErroConfiguracao, ErroRegraNegocio
from src.nucleo.utilitarios import ZERO, dec, q2

NOS_PERMITIDOS = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
    ast.Mod, ast.USub, ast.UAdd, ast.Compare, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq,
    ast.NotEq, ast.IfExp, ast.BoolOp, ast.And, ast.Or, ast.Call, ast.Name, ast.Load, ast.Constant,
)
FUNCOES = {"min": min, "max": max, "round": round, "abs": abs}
OPERADORES = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
              ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
              ast.Pow: lambda a, b: a ** b, ast.Mod: lambda a, b: a % b}
COMPARADORES = {ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
                ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
                ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b}


class AvaliadorFormula:
    """Avalia expressões aritméticas restritas do JSON de jurisdição."""

    def __init__(self, expressao: str):
        try:
            self.arvore = ast.parse(expressao, mode="eval")
        except SyntaxError as erro:
            raise ErroConfiguracao(f"Fórmula inválida: {expressao}") from erro
        self.expressao = expressao
        for no in ast.walk(self.arvore):
            if not isinstance(no, NOS_PERMITIDOS):
                raise ErroConfiguracao(f"Elemento não permitido na fórmula: {type(no).__name__}")
            if isinstance(no, ast.Constant) and not isinstance(no.value, (int, float)):
                raise ErroConfiguracao("Fórmula só aceita constantes numéricas")
            if isinstance(no, ast.Call):
                if not isinstance(no.func, ast.Name) or no.func.id not in FUNCOES or no.keywords:
                    raise ErroConfiguracao(f"Só são permitidas as funções {sorted(FUNCOES)}")

    def avaliar(self, variaveis: dict) -> Decimal:
        return dec(self._no(self.arvore, variaveis))

    def _no(self, no, variaveis):
        if isinstance(no, ast.Expression):
            return self._no(no.body, variaveis)
        if isinstance(no, ast.Constant):
            return dec(no.value)
        if isinstance(no, ast.Name):
            if no.id not in variaveis:
                raise ErroConfiguracao(f"Variável desconhecida na fórmula: {no.id}")
            return dec(variaveis[no.id])
        if isinstance(no, ast.BinOp):
            esquerda, direita = self._no(no.left, variaveis), self._no(no.right, variaveis)
            try:
                return OPERADORES[type(no.op)](esquerda, direita)
            except (ZeroDivisionError, KeyError) as erro:
                raise ErroRegraNegocio(f"Fórmula indeterminada: {erro}") from erro
        if isinstance(no, ast.UnaryOp):
            valor = self._no(no.operand, variaveis)
            return -valor if isinstance(no.op, ast.USub) else valor
        if isinstance(no, ast.Compare):
            atual = self._no(no.left, variaveis)
            for operador, proximo_no in zip(no.ops, no.comparators):
                proximo = self._no(proximo_no, variaveis)
                if not COMPARADORES[type(operador)](atual, proximo):
                    return False
                atual = proximo
            return True
        if isinstance(no, ast.IfExp):
            return self._no(no.body if self._no(no.test, variaveis) else no.orelse, variaveis)
        if isinstance(no, ast.BoolOp):
            valores = [bool(self._no(v, variaveis)) for v in no.values]
            return all(valores) if isinstance(no.op, ast.And) else any(valores)
        if isinstance(no, ast.Call):
            argumentos = [self._no(a, variaveis) for a in no.args]
            if no.func.id == "round" and len(argumentos) > 1:
                argumentos[1] = int(argumentos[1])
            return FUNCOES[no.func.id](*argumentos)
        raise ErroConfiguracao(f"Nó não suportado: {type(no).__name__}")  # pragma: no cover


def calcular(regra_efetiva: dict, contexto: dict) -> dict:
    """Devolve valor + memória de cálculo explicável (com cláusula de origem)."""
    especificacao = regra_efetiva["penalidade"]
    bruto = dec(contexto.get("valor_bruto", ZERO))
    modo = especificacao["modo"]
    memoria = []

    if modo == "ISENTA":
        valor, formula = ZERO, "isenta"
    elif modo == "FIXA":
        aliquota = dec(especificacao["percentual"])
        valor, formula = bruto * aliquota / 100, f"valor_bruto * {aliquota} / 100"
    elif modo == "ESCADA":
        dias = int(contexto.get("dias_restantes", 0))
        aliquota = dec(especificacao["percentual_padrao"])
        for faixa in especificacao["faixas"]:
            if dias > faixa["dias_min"]:
                aliquota = dec(faixa["percentual"])
                memoria.append(f"dias_restantes={dias} > {faixa['dias_min']} → {aliquota}%")
                break
        valor, formula = bruto * aliquota / 100, f"escada(dias_restantes={dias}) = {aliquota}%"
    else:
        formula = especificacao["expressao"]
        valor = AvaliadorFormula(formula).avaliar(contexto)

    adicional = dec(regra_efetiva.get("penalidade_adicional_percentual", ZERO))
    if adicional > 0:
        extra = bruto * adicional / 100
        valor += extra
        memoria.append(
            f"adicional do país do beneficiário: {adicional}% = {q2(extra)} "
            f"({regra_efetiva['origens'].get('penalidade_adicional_percentual', 'n/d')})"
        )

    valor = q2(max(ZERO, min(valor, bruto)))
    return {
        "valor": valor,
        "modo": modo,
        "formula": formula,
        "variaveis": {k: str(v) for k, v in contexto.items()},
        "memoria": memoria,
        "clausula": regra_efetiva["origens"].get("penalidade", "n/d"),
        "explicacao": especificacao.get("explicacao", "Fórmula fictícia de saída antecipada."),
    }