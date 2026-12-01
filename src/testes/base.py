"""Cenário reutilizável: app em diretório temporário + helpers de fluxo."""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from src.dados.jurisdicoes_padrao import JURISDICAO_NOVA_EXEMPLO
from src.dados.sementes import CONTA_AUR, CONTA_BOR
from src.menu.aplicacao import Aplicacao


class BaseTeste(unittest.TestCase):
    CONTA1 = CONTA_AUR
    CONTA2 = CONTA_BOR

    def setUp(self):
        self.diretorio = tempfile.mkdtemp(prefix="cartorio-teste-")
        self.app = Aplicacao(diretorio_dados=self.diretorio)
        self.cart = self.app.cartorio
        self.repo = self.app.repo
        self.relogio = self.app.relogio
        self.analista = self.repo.pessoa("P-SOF")
        self.operador = self.repo.pessoa("P-DIE")
        self.conferente = self.repo.pessoa("P-IAR")
        self.assessor = self.repo.pessoa("P-BRU")
        self.admin = self.repo.pessoa("P-ADM")
        self.auditora = self.repo.pessoa("P-HEL")

    def tearDown(self):
        shutil.rmtree(self.diretorio, ignore_errors=True)

    # ---------- helpers ----------
    def p(self, id_):
        return self.repo.pessoa(id_)

    def importar_cer(self):
        return self.cart.criar_jurisdicao(self.admin, JURISDICAO_NOVA_EXEMPLO)

    def abrir_caso(self, conta_id=None):
        return self.cart.comunicar_evento(self.assessor, conta_id or self.CONTA1,
                                          "2026-10-28", "ASSESSOR", "Evento fictício de teste")

    def pleito_de(self, caso, pessoa_id):
        return next(pl for pl in self.repo.pleitos_do_caso(caso.id) if pl.beneficiario_id == pessoa_id)

    def conferir_tudo(self, caso_id):
        caso = self.repo.caso(caso_id)
        documentos = [self.repo.documento(caso.documento_evento_id)]
        for pleito in self.repo.pleitos_do_caso(caso_id):
            documentos += self.repo.documentos_do_pleito(pleito)
        for documento in documentos:
            if documento.autenticidade == "NAO_VERIFICADA" and documento.emitente_id != self.conferente.id:
                self.cart.conferir_documento(self.conferente, documento.id, "VERIFICADA", "teste")

    def preparar(self, pleito, confirmar=True, avancar=True, revisar=True, score="0.95"):
        """Deixa o pleito APROVADO (documentos, conferência, confirmações, prazo, revisão)."""
        regra = self.cart.regra_do_pleito(self.analista, pleito.id)
        ator = self.p(pleito.guardiao_id) if pleito.menor and pleito.guardiao_id else self.p(pleito.beneficiario_id)
        existentes = {self.repo.documento(i).tipo for i in pleito.documentos}
        for tipo in regra["documentos_obrigatorios"]:
            if tipo in existentes or tipo == "ATESTADO_OBITO_FICTICIO":
                continue
            campos = {"forcar_score": score} if tipo == "PROVA_IDENTIDADE" else {}
            self.cart.anexar_documento(ator, pleito.id, tipo, campos)
        if pleito.menor and pleito.guardiao_id:
            self.cart.designar_guardiao(self.analista, pleito.id, pleito.guardiao_id)
        self.conferir_tudo(pleito.caso_id)
        if confirmar:
            for testemunha in self.repo.conta(pleito.conta_id).testemunhas[:regra["confirmacoes_independentes"]]:
                self.cart.confirmar_vinculo(self.p(testemunha), pleito.id)
        self.conferir_tudo(pleito.caso_id)
        if avancar:
            self.cart.avancar_tempo(horas=regra["prazo_contestacao_horas"] + 1)
        self.cart.gerar_parecer(self.analista, pleito.id)
        if revisar and regra["exige_revisao_humana"]:
            self.cart.revisar_parecer(self.analista, pleito.id, "APROVADO", "revisão de teste")
        return self.repo.pleito(pleito.id)

    def aprovar_e_escolher(self, pleito, tipo="RESGATE"):
        pleito = self.preparar(pleito)
        ator = self.p(pleito.guardiao_id) if pleito.menor else self.p(pleito.beneficiario_id)
        self.cart.escolher_saida(ator, pleito.id, tipo)
        self.conferir_tudo(pleito.caso_id)
        return self.repo.pleito(pleito.id)

    def caminho_exemplo_cer(self):
        return os.path.join(self.app.dir_exemplo, "CER.json")