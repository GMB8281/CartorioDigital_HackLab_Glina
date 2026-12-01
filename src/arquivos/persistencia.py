"""Repositório em listas + codec JSON (Decimal/dataclass) + escrita atômica."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields, is_dataclass
from decimal import Decimal

from src.nucleo.erros import ErroCartorio, ErroConcorrencia, ErroRegraNegocio
from src.nucleo.estados import EstadoCaso
from src.nucleo.modelos import (
    Caso, Confirmacao, Conta, Contestacao, Documento, Execucao, Indicacao, ItemParecer,
    Notificacao, Oferta, Parecer, Pessoa, Pleito, RegistroIdempotencia, VersaoInstrucao,
)
from src.nucleo.utilitarios import ZERO, hash_estrutura

MODELOS = {
    classe.__name__: classe
    for classe in (
        Pessoa, Indicacao, VersaoInstrucao, Conta, Documento, Confirmacao, Contestacao,
        ItemParecer, Parecer, Pleito, Caso, Execucao, Oferta, Notificacao, RegistroIdempotencia,
    )
}


def registrar_modelo(classe) -> None:
    """Permite que outros módulos (trilha, repositório) participem do codec."""
    MODELOS[classe.__name__] = classe


def codificar(objeto):
    if isinstance(objeto, Decimal):
        return {"__decimal__": str(objeto)}
    if is_dataclass(objeto):
        dados = {"__tipo__": type(objeto).__name__}
        dados.update({f.name: codificar(getattr(objeto, f.name)) for f in fields(objeto)})
        return dados
    if isinstance(objeto, dict):
        return {chave: codificar(valor) for chave, valor in objeto.items()}
    if isinstance(objeto, (list, tuple, set)):
        return [codificar(valor) for valor in objeto]
    return objeto


def decodificar(dado):
    if isinstance(dado, dict):
        if "__decimal__" in dado:
            return Decimal(dado["__decimal__"])
        if "__tipo__" in dado:
            classe = MODELOS.get(dado["__tipo__"])
            if classe is None:
                raise ErroCartorio(f"Tipo desconhecido no arquivo de estado: {dado['__tipo__']}")
            nomes = {f.name for f in fields(classe)}
            return classe(**{k: decodificar(v) for k, v in dado.items() if k in nomes})
        return {chave: decodificar(valor) for chave, valor in dado.items()}
    if isinstance(dado, list):
        return [decodificar(valor) for valor in dado]
    return dado


@dataclass
class Repositorio:
    pessoas: list = field(default_factory=list)
    contas: list = field(default_factory=list)
    casos: list = field(default_factory=list)
    pleitos: list = field(default_factory=list)
    documentos: list = field(default_factory=list)
    execucoes: list = field(default_factory=list)
    ofertas: list = field(default_factory=list)
    notificacoes: list = field(default_factory=list)
    idempotencia: list = field(default_factory=list)

    # ---------- buscas ----------
    def _achar(self, lista: list, id_: str, rotulo: str):
        for item in lista:
            if item.id == id_:
                return item
        raise ErroRegraNegocio(f"{rotulo} '{id_}' não encontrado")

    def pessoa(self, id_): return self._achar(self.pessoas, id_, "Pessoa")
    def conta(self, id_): return self._achar(self.contas, id_, "Conta")
    def caso(self, id_): return self._achar(self.casos, id_, "Caso")
    def pleito(self, id_): return self._achar(self.pleitos, id_, "Pleito")
    def documento(self, id_): return self._achar(self.documentos, id_, "Documento")
    def execucao(self, id_): return self._achar(self.execucoes, id_, "Execução")
    def oferta(self, id_): return self._achar(self.ofertas, id_, "Oferta")

    def pleitos_do_caso(self, caso_id): return [p for p in self.pleitos if p.caso_id == caso_id]
    def casos_da_conta(self, conta_id): return [c for c in self.casos if c.conta_id == conta_id]
    def documentos_do_pleito(self, pleito): return [self.documento(i) for i in pleito.documentos]

    def caso_aberto(self, conta_id):
        return next((c for c in self.casos_da_conta(conta_id)
                     if c.estado not in (EstadoCaso.CONCLUIDO, EstadoCaso.CANCELADO)), None)

    def versao_ativa(self, conta):
        return next((v for v in conta.versoes if v.ativa), None)

    def total_percentual(self, conta):
        versao = self.versao_ativa(conta)
        if not versao:
            return ZERO
        return sum((i.percentual for i in versao.beneficiarios if i.status == "ATIVA"), ZERO)

    # ---------- idempotência ----------
    def buscar_idempotente(self, chave):
        return next((r for r in self.idempotencia if r.chave == chave), None)

    def registrar_idempotente(self, chave, operacao, resultado_id, instante, hash_requisicao):
        existente = self.buscar_idempotente(chave)
        if existente:
            if existente.hash_requisicao != hash_requisicao:
                raise ErroConcorrencia(f"Chave '{chave}' reutilizada com payload diferente")
            return existente
        registro = RegistroIdempotencia(chave, operacao, resultado_id, instante, hash_requisicao)
        self.idempotencia.append(registro)
        return registro


registrar_modelo(Repositorio)


def salvar(repo: Repositorio, caminho: str) -> str:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(codificar(repo), arquivo, ensure_ascii=False, indent=1)
    os.replace(temporario, caminho)  # troca atômica
    return caminho


def carregar(caminho: str) -> Repositorio:
    with open(caminho, "r", encoding="utf-8") as arquivo:
        return decodificar(json.load(arquivo))


def resumo_conta(repo: Repositorio, conta) -> list:
    return [
        conta.id, repo.pessoa(conta.titular_id).nome, conta.jurisdicao, conta.estado,
        str(conta.quantidade), str(repo.total_percentual(conta)) + "%",
        f"v{repo.versao_ativa(conta).numero}" if repo.versao_ativa(conta) else "-",
    ]


def hash_requisicao(dados: dict) -> str:
    return hash_estrutura(dados)