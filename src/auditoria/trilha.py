"""Trilha encadeada por hash: quem, quando, estado anterior/novo, versão da regra."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from src.arquivos import persistencia
from src.arquivos.persistencia import codificar, decodificar
from src.nucleo.erros import ErroCartorio
from src.nucleo.utilitarios import hash_texto, iso

CAMPOS_PROIBIDOS = (
    "senha", "token", "sessao", "session", "cpf", "rg", "biometria", "conteudo",
    "documento_texto", "email", "telefone", "endereco", "nome_completo",
)


@dataclass
class RegistroAuditoria:
    seq: int
    instante: str
    acao: str
    ator_id: str
    papel: str
    conta_id: str = ""
    caso_id: str = ""
    pleito_id: str = ""
    estado_anterior: str = ""
    estado_novo: str = ""
    versao_regra: str = ""
    chave_idempotencia: str = ""
    detalhes: dict = field(default_factory=dict)
    hash_anterior: str = ""
    hash: str = ""


persistencia.registrar_modelo(RegistroAuditoria)


class Trilha:
    def __init__(self, caminho: str, relogio):
        self.caminho = caminho
        self.relogio = relogio
        self.registros: list[RegistroAuditoria] = []
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        if os.path.isfile(caminho):
            with open(caminho, "r", encoding="utf-8") as arquivo:
                for linha in arquivo:
                    if linha.strip():
                        self.registros.append(decodificar(json.loads(linha)))

    # ---------- escrita ----------
    def registrar(self, acao, ator_id, papel, *, conta_id="", caso_id="", pleito_id="",
                  estado_anterior="", estado_novo="", versao_regra="",
                  chave_idempotencia="", detalhes=None) -> RegistroAuditoria:
        detalhes = dict(detalhes or {})
        for chave in detalhes:
            if any(proibido in str(chave).lower() for proibido in CAMPOS_PROIBIDOS):
                raise ErroCartorio(f"Campo proibido na trilha de auditoria: {chave}")
        anterior = self.registros[-1].hash if self.registros else "GENESIS"
        registro = RegistroAuditoria(
            seq=len(self.registros) + 1, instante=iso(self.relogio.agora()), acao=acao,
            ator_id=ator_id, papel=papel, conta_id=conta_id, caso_id=caso_id, pleito_id=pleito_id,
            estado_anterior=estado_anterior, estado_novo=estado_novo, versao_regra=versao_regra,
            chave_idempotencia=chave_idempotencia, detalhes=detalhes, hash_anterior=anterior,
        )
        registro.hash = self._hash(registro)
        self.registros.append(registro)
        with open(self.caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(codificar(registro), ensure_ascii=False) + "\n")
        return registro

    @staticmethod
    def _hash(registro: RegistroAuditoria) -> str:
        nucleo = {
            "seq": registro.seq, "instante": registro.instante, "acao": registro.acao,
            "ator_id": registro.ator_id, "papel": registro.papel, "conta_id": registro.conta_id,
            "caso_id": registro.caso_id, "pleito_id": registro.pleito_id,
            "estado_anterior": registro.estado_anterior, "estado_novo": registro.estado_novo,
            "versao_regra": registro.versao_regra, "chave_idempotencia": registro.chave_idempotencia,
            "detalhes": registro.detalhes,
        }
        return hash_texto(registro.hash_anterior + json.dumps(nucleo, sort_keys=True, default=str))

    # ---------- leitura ----------
    def verificar_integridade(self) -> list[str]:
        problemas = []
        anterior = "GENESIS"
        for indice, registro in enumerate(self.registros, start=1):
            if registro.seq != indice:
                problemas.append(f"seq fora de ordem na posição {indice}")
            if registro.hash_anterior != anterior:
                problemas.append(f"elo quebrado no registro {registro.seq}")
            if self._hash(registro) != registro.hash:
                problemas.append(f"hash inválido no registro {registro.seq} ({registro.acao})")
            anterior = registro.hash
        return problemas

    @staticmethod
    def redigido(registro: RegistroAuditoria) -> dict:
        """Versão sem identificação de ator nem detalhes: pode sair do acesso controlado."""
        return {
            "seq": registro.seq, "instante": registro.instante, "acao": registro.acao,
            "papel": registro.papel, "caso_id": registro.caso_id, "pleito_id": registro.pleito_id,
            "estado_anterior": registro.estado_anterior, "estado_novo": registro.estado_novo,
            "versao_regra": registro.versao_regra, "hash": registro.hash[:16],
        }

    def filtrar(self, caso_id=None, pleito_id=None, acao=None, limite=None) -> list:
        resultado = self.registros
        if caso_id:
            resultado = [r for r in resultado if r.caso_id == caso_id]
        if pleito_id:
            resultado = [r for r in resultado if r.pleito_id == pleito_id]
        if acao:
            resultado = [r for r in resultado if r.acao == acao]
        return resultado[-limite:] if limite else list(resultado)