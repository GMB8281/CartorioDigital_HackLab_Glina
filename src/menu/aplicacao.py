"""Bootstrap: diretórios, catálogo, sementes, cofre, trilha e fachada."""
from __future__ import annotations

import json
import os

from src.arquivos import persistencia
from src.arquivos.cofre import CofreDocumentos
from src.auditoria.trilha import Trilha
from src.dados.jurisdicoes_padrao import JURISDICAO_NOVA_EXEMPLO, JURISDICOES_PADRAO
from src.dados.sementes import semear
from src.nucleo.utilitarios import RelogioSimulado
from src.regras.catalogo import CatalogoRegras
from src.seguranca.autorizacao import Guarda
from src.servicos.cartorio import Cartorio
from src.servicos.contexto import Contexto
from src.servicos.mercado import MercadoSecundario


class Aplicacao:
    def __init__(self, diretorio_dados: str = "data", relogio=None, recomecar: bool = False):
        self.diretorio = os.path.abspath(diretorio_dados)
        self.dir_regras = os.path.join(self.diretorio, "regras")
        self.dir_exemplo = os.path.join(self.diretorio, "regras_exemplo")
        self.dir_docs = os.path.join(self.diretorio, "documentos")
        self.dir_auditoria = os.path.join(self.diretorio, "auditoria")
        self.dir_export = os.path.join(self.diretorio, "exportacoes")
        for diretorio in (self.diretorio, self.dir_regras, self.dir_exemplo,
                          self.dir_docs, self.dir_auditoria, self.dir_export):
            os.makedirs(diretorio, exist_ok=True)

        self.arquivo_estado = os.path.join(self.diretorio, "estado.json")
        self.arquivo_trilha = os.path.join(self.dir_auditoria, "trilha.jsonl")
        if recomecar:
            for arquivo in (self.arquivo_estado, self.arquivo_trilha):
                if os.path.isfile(arquivo):
                    os.remove(arquivo)

        self.relogio = relogio or RelogioSimulado()
        self._gravar_regras_padrao()
        self.catalogo = CatalogoRegras(self.dir_regras)
        self.catalogo.carregar_diretorio()

        self.repo = (persistencia.carregar(self.arquivo_estado)
                     if os.path.isfile(self.arquivo_estado) else persistencia.Repositorio())
        self.trilha = Trilha(self.arquivo_trilha, self.relogio)
        self.cofre = CofreDocumentos(self.dir_docs, self.repo, self.relogio)
        self.mercado = MercadoSecundario(self.repo)
        self.guarda = Guarda(self.repo)
        self.ctx = Contexto(self.repo, self.catalogo, self.trilha, self.cofre,
                            self.mercado, self.guarda, self.relogio)
        self.cartorio = Cartorio(self.ctx)

        if not self.repo.pessoas:
            semear(self.repo, self.relogio)
            self.trilha.registrar("SISTEMA_SEMEADO", "P-SIS", "SISTEMA",
                                  detalhes={"contas": len(self.repo.contas), "pessoas": len(self.repo.pessoas)})
            self.salvar()
        self.ator = self.repo.pessoa("P-ADM")

    def _gravar_regras_padrao(self):
        for regra in JURISDICOES_PADRAO:
            caminho = os.path.join(self.dir_regras, f"{regra['codigo']}.json")
            if not os.path.isfile(caminho):
                with open(caminho, "w", encoding="utf-8") as arquivo:
                    json.dump(regra, arquivo, ensure_ascii=False, indent=2)
        exemplo = os.path.join(self.dir_exemplo, f"{JURISDICAO_NOVA_EXEMPLO['codigo']}.json")
        if not os.path.isfile(exemplo):
            with open(exemplo, "w", encoding="utf-8") as arquivo:
                json.dump(JURISDICAO_NOVA_EXEMPLO, arquivo, ensure_ascii=False, indent=2)

    def salvar(self) -> str:
        return persistencia.salvar(self.repo, self.arquivo_estado)

    def recarregar(self):
        if os.path.isfile(self.arquivo_estado):
            self.repo = persistencia.carregar(self.arquivo_estado)
            self.ctx.repo = self.repo
            self.guarda.repo = self.repo
            self.cofre.repo = self.repo
            self.mercado.repo = self.repo
            self.ator = self.repo.pessoa(self.ator.id)
        self.catalogo.recarregar_se_mudou()
        return self.repo