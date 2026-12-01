"""Relógio (real/simulado), ids, hashes, Decimal e formatação."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

CENTAVO = Decimal("0.01")
ZERO = Decimal("0")
CEM = Decimal("100")


def dec(valor) -> Decimal:
    """Converte qualquer coisa em Decimal sem erro de float."""
    if isinstance(valor, Decimal):
        return valor
    if valor is None:
        return ZERO
    return Decimal(str(valor).strip().replace(",", "."))


def q2(valor) -> Decimal:
    return dec(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


class Relogio:
    def agora(self) -> datetime:  # pragma: no cover - interface
        raise NotImplementedError


class RelogioReal(Relogio):
    def agora(self) -> datetime:
        return datetime.now(timezone.utc)


class RelogioSimulado(Relogio):
    """Permite testar prazos de 48/72h em segundos."""

    def __init__(self, inicio: datetime | None = None):
        self._instante = inicio or datetime(2026, 11, 2, 9, 0, tzinfo=timezone.utc)

    def agora(self) -> datetime:
        return self._instante

    def avancar(self, horas: float = 0, dias: float = 0) -> datetime:
        self._instante = self._instante + timedelta(hours=horas, days=dias)
        return self._instante


def iso(instante: datetime) -> str:
    return instante.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def de_iso(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def novo_id(prefixo: str) -> str:
    return f"{prefixo}-{uuid.uuid4().hex[:6].upper()}"


def hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def hash_estrutura(dados) -> str:
    return hash_texto(json.dumps(dados, sort_keys=True, ensure_ascii=False, default=str))


def dinheiro(valor, moeda: str = "CR$") -> str:
    texto = f"{q2(valor):,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")
    return f"{moeda} {texto}"


def percentual(valor) -> str:
    return f"{q2(valor)}%"


def score_biometrico_simulado(pessoa_id: str, nonce: str = "") -> Decimal:
    """Biometria 100% sintética e determinística (nenhum dado real)."""
    bruto = int(hash_texto(f"{pessoa_id}|{nonce}")[:8], 16) / 0xFFFFFFFF
    return q2(Decimal("0.70") + Decimal(str(bruto)) * Decimal("0.29"))