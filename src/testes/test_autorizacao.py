"""Autorização, segregação de funções e integridade/privacidade da trilha."""
from __future__ import annotations

import os

from src.nucleo.erros import ErroAutorizacao, ErroCartorio, ErroRegraNegocio
from src.testes.base import BaseTeste


class TesteAutorizacao(BaseTeste):
    def test_matriz_permite_e_neg(self):
        self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                        [{"pessoa_id": "P-MAR", "percentual": "60"},
                                         {"pessoa_id": "P-TEO", "percentual": "40"}], "permitido")
        with self.assertRaises(ErroAutorizacao):
            self.cart.indicar_beneficiarios(self.p("P-MAR"), self.CONTA1,
                                            [{"pessoa_id": "P-MAR", "percentual": "100"}], "negado")
        with self.assertRaises(ErroAutorizacao):
            self.cart.executar(self.p("P-CEL"), "PLE-QUALQUER")

    def test_titular_so_mexe_na_propria_conta(self):
        with self.assertRaises(ErroAutorizacao):
            self.cart.indicar_beneficiarios(self.p("P-HAN"), self.CONTA1,
                                            [{"pessoa_id": "P-KEN", "percentual": "100"}], "conta alheia")

    def test_testemunha_fora_do_pool_nao_confirma(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        with self.assertRaises(ErroAutorizacao):
            self.cart.confirmar_vinculo(self.p("P-MRT"), marina.id)

    def test_beneficiario_nao_confirma_o_proprio_vinculo(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        pessoa = self.p("P-MAR")
        pessoa.papeis.append("TESTEMUNHA")
        self.repo.conta(self.CONTA1).testemunhas.append("P-MAR")
        with self.assertRaises(ErroAutorizacao):
            self.cart.confirmar_vinculo(pessoa, marina.id)

    def test_operador_que_confirmou_nao_executa(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        self.p("P-DIE").papeis.append("TESTEMUNHA")
        self.repo.conta(self.CONTA1).testemunhas[0] = "P-DIE"
        marina = self.aprovar_e_escolher(marina)
        with self.assertRaises(ErroAutorizacao):
            self.cart.executar(self.operador, marina.id)
        self.assertFalse(self.repo.execucoes)

    def test_analista_que_confirmou_nao_revisa(self):
        caso = self.abrir_caso()
        teo = self.pleito_de(caso, "P-TEO")
        self.p("P-SOF").papeis.append("TESTEMUNHA")
        self.repo.conta(self.CONTA1).testemunhas[0] = "P-SOF"
        teo = self.preparar(teo, revisar=False)
        with self.assertRaises(ErroAutorizacao):
            self.cart.revisar_parecer(self.analista, teo.id, "APROVADO", "conflito de papéis")

    def test_quem_emite_nao_confere_o_documento(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        self.p("P-IAR").papeis.append("ASSESSOR")
        documento = self.cart.anexar_documento(self.conferente, marina.id, "COMPROVACAO_VINCULO")
        with self.assertRaises(ErroAutorizacao):
            self.cart.conferir_documento(self.conferente, documento.id, "VERIFICADA")

    def test_trilha_integra_e_adulteracao_detectada(self):
        caso = self.abrir_caso()
        self.preparar(self.pleito_de(caso, "P-MAR"))
        self.assertTrue(self.cart.verificar_trilha(self.auditora)["integra"])
        self.app.trilha.registros[3].acao = "ACAO_FALSIFICADA"
        resultado = self.cart.verificar_trilha(self.auditora)
        self.assertFalse(resultado["integra"])
        self.assertTrue(resultado["problemas"])

    def test_campos_proibidos_nao_entram_na_trilha(self):
        with self.assertRaises(ErroCartorio):
            self.app.trilha.registrar("TESTE", "P-ADM", "ADMINISTRADOR", detalhes={"senha": "123"})
        with self.assertRaises(ErroCartorio):
            self.app.trilha.registrar("TESTE", "P-ADM", "ADMINISTRADOR", detalhes={"biometria": "template"})

    def test_pii_fica_fora_do_arquivo_de_auditoria(self):
        caso = self.abrir_caso()
        self.preparar(self.pleito_de(caso, "P-MAR"))
        with open(self.app.arquivo_trilha, "r", encoding="utf-8") as arquivo:
            conteudo = arquivo.read()
        for pessoa in self.repo.pessoas:
            self.assertNotIn(pessoa.nome, conteudo)
            for valor in pessoa.contato.values():
                self.assertNotIn(str(valor), conteudo)

    def test_leitura_da_trilha_exige_papel(self):
        with self.assertRaises(ErroAutorizacao):
            self.cart.ler_trilha(self.p("P-OTA"), {"limite": 5})
        redigida = self.cart.ler_trilha(self.analista, {"limite": 5})
        self.assertTrue(redigida)
        self.assertNotIn("ator_id", redigida[0])

    def test_documento_adulterado_e_detectado_no_cofre(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        documento = self.cart.anexar_documento(self.p("P-MAR"), marina.id, "COMPROVACAO_VINCULO")
        with open(documento.caminho, "a", encoding="utf-8") as arquivo:
            arquivo.write("\nlinha inserida indevidamente\n")
        with self.assertRaises(ErroCartorio):
            self.cart.ler_documento(self.auditora, documento.id)