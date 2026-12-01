"""Contexto compartilhado + helpers de transição/auditoria."""
from __future__ import annotations

from dataclasses import dataclass, field

from src.nucleo.estados import (
    TRANSICOES_CASO, TRANSICOES_CONTA, TRANSICOES_PLEITO, pode, validar,
)
from src.nucleo.utilitarios import iso


@dataclass
class Contexto:
    repo: object
    catalogo: object
    trilha: object
    cofre: object
    mercado: object
    guarda: object
    relogio: object
    servicos: dict = field(default_factory=dict)

    @property
    def sistema(self):
        return self.repo.pessoa("P-SIS")

    def agora(self) -> str:
        return iso(self.relogio.agora())

    def auditar(self, acao, ator, **campos):
        return self.trilha.registrar(acao, ator.id, ator.papeis[0], **campos)

    def versao_regra(self, pleito) -> str:
        return "+".join(f"{codigo}@{versao}" for codigo, versao in sorted(pleito.versoes_regra.items()))

    def transicionar_pleito(self, pleito, novo, ator, acao, detalhes=None):
        anterior = pleito.estado
        validar(TRANSICOES_PLEITO, anterior, novo, f"pleito {pleito.id}")
        pleito.estado = novo
        pleito.historico.append({"instante": self.agora(), "ator": ator.id, "acao": acao,
                                 "de": anterior, "para": novo})
        self.auditar(acao, ator, conta_id=pleito.conta_id, caso_id=pleito.caso_id,
                     pleito_id=pleito.id, estado_anterior=anterior, estado_novo=novo,
                     versao_regra=self.versao_regra(pleito), detalhes=detalhes)
        return pleito

    def transicionar_caso(self, caso, novo, ator, acao, detalhes=None):
        anterior = caso.estado
        validar(TRANSICOES_CASO, anterior, novo, f"caso {caso.id}")
        caso.estado = novo
        self.auditar(acao, ator, conta_id=caso.conta_id, caso_id=caso.id,
                     estado_anterior=anterior, estado_novo=novo,
                     versao_regra="+".join(f"{c}@{v}" for c, v in sorted(caso.versoes_regra.items())),
                     detalhes=detalhes)
        return caso

    def transicionar_conta(self, conta, novo, ator, acao, detalhes=None):
        anterior = conta.estado
        validar(TRANSICOES_CONTA, anterior, novo, f"conta {conta.id}")
        conta.estado = novo
        self.auditar(acao, ator, conta_id=conta.id, estado_anterior=anterior,
                     estado_novo=novo, detalhes=detalhes)
        return conta

    def pode_pleito(self, atual, novo) -> bool:
        return pode(TRANSICOES_PLEITO, atual, novo)

    def pode_caso(self, atual, novo) -> bool:
        return pode(TRANSICOES_CASO, atual, novo)