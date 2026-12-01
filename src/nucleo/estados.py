"""Máquinas de estado explícitas: conta, caso e pleito."""
from __future__ import annotations

from src.nucleo.erros import ErroTransicao


class EstadoConta:
    ATIVA = "ATIVA"
    EM_ANALISE_SUCESSORIA = "EM_ANALISE_SUCESSORIA"
    EM_SUCESSAO = "EM_SUCESSAO"
    LIQUIDADA = "LIQUIDADA"
    BLOQUEADA_CUSTODIA = "BLOQUEADA_CUSTODIA"


class EstadoCaso:
    ABERTO = "ABERTO"
    EM_ANALISE = "EM_ANALISE"
    EM_DECISAO = "EM_DECISAO"
    PARCIALMENTE_EXECUTADO = "PARCIALMENTE_EXECUTADO"
    SUSPENSO = "SUSPENSO"
    CONCLUIDO = "CONCLUIDO"
    CANCELADO = "CANCELADO"


class EstadoPleito:
    ABERTO = "ABERTO"
    EM_VERIFICACAO = "EM_VERIFICACAO"
    PENDENTE_DOCUMENTOS = "PENDENTE_DOCUMENTOS"
    EM_CONTESTACAO = "EM_CONTESTACAO"
    AGUARDANDO_REVISAO = "AGUARDANDO_REVISAO"
    APROVADO = "APROVADO"
    EM_EXECUCAO = "EM_EXECUCAO"
    EXECUTADO = "EXECUTADO"
    SUSPENSO = "SUSPENSO"
    NEGADO = "NEGADO"
    CANCELADO = "CANCELADO"


TRANSICOES_CONTA = {
    EstadoConta.ATIVA: (EstadoConta.EM_ANALISE_SUCESSORIA, EstadoConta.BLOQUEADA_CUSTODIA),
    EstadoConta.EM_ANALISE_SUCESSORIA: (
        EstadoConta.ATIVA, EstadoConta.EM_SUCESSAO, EstadoConta.LIQUIDADA,
    ),
    EstadoConta.EM_SUCESSAO: (
        EstadoConta.ATIVA, EstadoConta.LIQUIDADA, EstadoConta.EM_ANALISE_SUCESSORIA,
    ),
    EstadoConta.LIQUIDADA: (EstadoConta.ATIVA,),
    EstadoConta.BLOQUEADA_CUSTODIA: (EstadoConta.ATIVA,),
}

TRANSICOES_CASO = {
    EstadoCaso.ABERTO: (EstadoCaso.EM_ANALISE, EstadoCaso.CANCELADO),
    EstadoCaso.EM_ANALISE: (
        EstadoCaso.EM_DECISAO, EstadoCaso.PARCIALMENTE_EXECUTADO,
        EstadoCaso.CONCLUIDO, EstadoCaso.SUSPENSO, EstadoCaso.CANCELADO,
    ),
    EstadoCaso.EM_DECISAO: (
        EstadoCaso.PARCIALMENTE_EXECUTADO, EstadoCaso.CONCLUIDO,
        EstadoCaso.SUSPENSO, EstadoCaso.CANCELADO, EstadoCaso.EM_ANALISE,
    ),
    EstadoCaso.PARCIALMENTE_EXECUTADO: (
        EstadoCaso.CONCLUIDO, EstadoCaso.SUSPENSO, EstadoCaso.CANCELADO, EstadoCaso.EM_ANALISE,
    ),
    EstadoCaso.SUSPENSO: (
        EstadoCaso.EM_ANALISE, EstadoCaso.EM_DECISAO, EstadoCaso.CANCELADO, EstadoCaso.CONCLUIDO,
    ),
    EstadoCaso.CONCLUIDO: (),
    EstadoCaso.CANCELADO: (),
}

TRANSICOES_PLEITO = {
    EstadoPleito.ABERTO: (
        EstadoPleito.EM_VERIFICACAO, EstadoPleito.PENDENTE_DOCUMENTOS,
        EstadoPleito.EM_CONTESTACAO, EstadoPleito.AGUARDANDO_REVISAO,
        EstadoPleito.APROVADO, EstadoPleito.NEGADO, EstadoPleito.SUSPENSO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.EM_VERIFICACAO: (
        EstadoPleito.PENDENTE_DOCUMENTOS, EstadoPleito.EM_CONTESTACAO,
        EstadoPleito.AGUARDANDO_REVISAO, EstadoPleito.APROVADO,
        EstadoPleito.NEGADO, EstadoPleito.SUSPENSO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.PENDENTE_DOCUMENTOS: (
        EstadoPleito.EM_VERIFICACAO, EstadoPleito.EM_CONTESTACAO,
        EstadoPleito.AGUARDANDO_REVISAO, EstadoPleito.APROVADO,
        EstadoPleito.NEGADO, EstadoPleito.SUSPENSO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.EM_CONTESTACAO: (
        EstadoPleito.PENDENTE_DOCUMENTOS, EstadoPleito.AGUARDANDO_REVISAO,
        EstadoPleito.APROVADO, EstadoPleito.NEGADO, EstadoPleito.SUSPENSO,
        EstadoPleito.CANCELADO, EstadoPleito.EM_VERIFICACAO,
    ),
    EstadoPleito.AGUARDANDO_REVISAO: (
        EstadoPleito.APROVADO, EstadoPleito.PENDENTE_DOCUMENTOS, EstadoPleito.EM_CONTESTACAO,
        EstadoPleito.NEGADO, EstadoPleito.SUSPENSO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.APROVADO: (
        EstadoPleito.EM_EXECUCAO, EstadoPleito.AGUARDANDO_REVISAO,
        EstadoPleito.PENDENTE_DOCUMENTOS, EstadoPleito.EM_CONTESTACAO,
        EstadoPleito.SUSPENSO, EstadoPleito.NEGADO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.EM_EXECUCAO: (
        EstadoPleito.EXECUTADO, EstadoPleito.APROVADO,
        EstadoPleito.SUSPENSO, EstadoPleito.NEGADO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.SUSPENSO: (
        EstadoPleito.EM_VERIFICACAO, EstadoPleito.AGUARDANDO_REVISAO,
        EstadoPleito.NEGADO, EstadoPleito.CANCELADO,
    ),
    EstadoPleito.EXECUTADO: (),
    EstadoPleito.NEGADO: (),
    EstadoPleito.CANCELADO: (),
}

TERMINAIS_PLEITO = (EstadoPleito.EXECUTADO, EstadoPleito.NEGADO, EstadoPleito.CANCELADO)
TERMINAIS_CASO = (EstadoCaso.CONCLUIDO, EstadoCaso.CANCELADO)
AVALIAVEIS_PLEITO = (
    EstadoPleito.ABERTO, EstadoPleito.EM_VERIFICACAO, EstadoPleito.PENDENTE_DOCUMENTOS,
    EstadoPleito.EM_CONTESTACAO, EstadoPleito.AGUARDANDO_REVISAO,
    EstadoPleito.APROVADO, EstadoPleito.SUSPENSO,
)


def pode(tabela: dict, atual: str, novo: str) -> bool:
    return novo in tabela.get(atual, ())


def validar(tabela: dict, atual: str, novo: str, rotulo: str) -> None:
    if atual == novo:
        return
    if not pode(tabela, atual, novo):
        raise ErroTransicao(f"{rotulo}: transição {atual} → {novo} não é permitida")