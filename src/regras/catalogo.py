"""Catálogo de jurisdições com versões (hot-reload de JSON, sem reprogramar)."""
from __future__ import annotations

import copy
import json
import os

from src.nucleo.erros import ErroConfiguracao
from src.regras.esquema import validar


class CatalogoRegras:
    def __init__(self, diretorio: str):
        self.diretorio = diretorio
        os.makedirs(diretorio, exist_ok=True)
        self._versoes: dict[str, list[dict]] = {}
        self._mtimes: dict[str, float] = {}

    # ---------- escrita ----------
    def registrar(self, dados: dict) -> dict:
        regra = validar(dados)
        codigo = regra["codigo"]
        historico = self._versoes.setdefault(codigo, [])
        if historico and historico[-1]["versao"] == regra["versao"]:
            if json.dumps(historico[-1], sort_keys=True, default=str) != json.dumps(
                regra, sort_keys=True, default=str
            ):
                raise ErroConfiguracao(
                    f"{codigo}@{regra['versao']} já existe com conteúdo diferente. "
                    "Incremente o campo 'versao' para alterar a regra."
                )
            return copy.deepcopy(historico[-1])
        historico.append(regra)
        return copy.deepcopy(regra)

    def gravar(self, dados: dict) -> str:
        regra = validar(dados)
        caminho = os.path.join(self.diretorio, f"{regra['codigo']}.json")
        with open(caminho, "w", encoding="utf-8") as arquivo:
            json.dump(regra, arquivo, ensure_ascii=False, indent=2, default=str)
        self._mtimes[caminho] = os.path.getmtime(caminho)
        return caminho

    def importar_arquivo(self, caminho: str) -> dict:
        if not os.path.isfile(caminho):
            raise ErroConfiguracao(f"Arquivo de jurisdição não encontrado: {caminho}")
        with open(caminho, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        regra = self.registrar(dados)
        destino = os.path.join(self.diretorio, f"{regra['codigo']}.json")
        if os.path.abspath(destino) != os.path.abspath(caminho):
            self.gravar(regra)
        return copy.deepcopy(regra)

    # ---------- leitura ----------
    def carregar_diretorio(self) -> list[str]:
        carregados = []
        for nome in sorted(os.listdir(self.diretorio)):
            if nome.lower().endswith(".json"):
                caminho = os.path.join(self.diretorio, nome)
                carregados.append(self.importar_arquivo(caminho)["codigo"])
                self._mtimes[caminho] = os.path.getmtime(caminho)
        return carregados

    def recarregar_se_mudou(self) -> list[str]:
        alterados = []
        for nome in sorted(os.listdir(self.diretorio)):
            if not nome.lower().endswith(".json"):
                continue
            caminho = os.path.join(self.diretorio, nome)
            mtime = os.path.getmtime(caminho)
            if self._mtimes.get(caminho) != mtime:
                alterados.append(self.importar_arquivo(caminho)["codigo"])
                self._mtimes[caminho] = mtime
        return alterados

    def existe(self, codigo: str) -> bool:
        return codigo.upper() in self._versoes

    def codigos(self) -> list[str]:
        return sorted(self._versoes)

    def versoes(self, codigo: str) -> list[str]:
        return [r["versao"] for r in self._versoes.get(codigo.upper(), [])]

    def atual(self, codigo: str) -> dict:
        return self.obter(codigo)

    def obter(self, codigo: str, versao: str | None = None) -> dict:
        codigo = codigo.upper()
        historico = self._versoes.get(codigo)
        if not historico:
            raise ErroConfiguracao(
                f"Jurisdição '{codigo}' não está no catálogo. Importe a regra antes de decidir "
                "(o cartório não aplica regra inexistente)."
            )
        if versao is None:
            return copy.deepcopy(historico[-1])
        for regra in historico:
            if regra["versao"] == versao:
                return copy.deepcopy(regra)
        raise ErroConfiguracao(f"Versão '{versao}' inexistente para {codigo}")