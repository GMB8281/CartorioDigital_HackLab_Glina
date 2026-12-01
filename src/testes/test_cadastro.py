"""Cadastro: percentuais, duplicidade, versões, revogação, guardiões, prova de vida."""
from __future__ import annotations

from src.nucleo.erros import ErroRegraNegocio
from src.nucleo.estados import EstadoCaso, EstadoConta, EstadoPleito
from src.testes.base import BaseTeste


class TesteCadastro(BaseTeste):
    def test_soma_percentual_diferente_de_100(self):
        with self.assertRaises(ErroRegraNegocio):
            self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                            [{"pessoa_id": "P-MAR", "percentual": "60"},
                                             {"pessoa_id": "P-TEO", "percentual": "30"}], "soma 90")

    def test_beneficiario_duplicado(self):
        with self.assertRaises(ErroRegraNegocio):
            self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                            [{"pessoa_id": "P-MAR", "percentual": "60"},
                                             {"pessoa_id": "P-MAR", "percentual": "40"}], "duplicado")

    def test_historico_de_versoes_preservado(self):
        conta = self.repo.conta(self.CONTA1)
        self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                        [{"pessoa_id": "P-MAR", "percentual": "50"},
                                         {"pessoa_id": "P-TEO", "percentual": "50"}], "meio a meio")
        self.assertEqual(len(conta.versoes), 2)
        self.assertFalse(conta.versoes[0].ativa)
        self.assertTrue(conta.versoes[1].ativa)
        self.assertEqual(conta.versoes[1].revoga_versao, 1)
        self.assertNotEqual(conta.versoes[0].hash_conteudo, conta.versoes[1].hash_conteudo)

    def test_revogacao_de_indicacao_anterior(self):
        versoes = self.cart.historico_instrucoes(self.p("P-HAN"), self.CONTA2)
        ativa = self.repo.versao_ativa(self.repo.conta(self.CONTA2))
        self.assertEqual(ativa.numero, 2)
        self.assertIn("P-PAU", [i.pessoa_id for i in ativa.beneficiarios if i.status == "REVOGADA"])
        self.assertIn("P-PAU", [i.pessoa_id for i in versoes[0].beneficiarios if i.status == "ATIVA"])
        nova = self.cart.revogar_indicacao(self.p("P-HAN"), self.CONTA2, "P-LIA", "revogação de teste",
                                           [{"pessoa_id": "P-KEN", "percentual": "100"}])
        self.assertEqual(nova.numero, 3)
        self.assertEqual(self.repo.total_percentual(self.repo.conta(self.CONTA2)), 100)

    def test_alteracao_bloqueada_apos_inicio_da_analise(self):
        self.abrir_caso()
        with self.assertRaises(ErroRegraNegocio):
            self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                            [{"pessoa_id": "P-MAR", "percentual": "100"}], "tarde demais")
        self.assertEqual(self.repo.conta(self.CONTA1).estado, EstadoConta.EM_ANALISE_SUCESSORIA)

    def test_prova_de_vida_cancela_caso_e_reativa_conta(self):
        caso = self.abrir_caso()
        resultado = self.cart.prova_de_vida(self.p("P-OTA"), self.CONTA1, "titular internado")
        self.assertEqual(self.repo.caso(caso.id).estado, EstadoCaso.CANCELADO)
        self.assertEqual(self.repo.conta(self.CONTA1).estado, EstadoConta.ATIVA)
        self.assertTrue(all(self.repo.pleito(i).estado == EstadoPleito.CANCELADO for i in caso.pleitos))
        self.assertTrue(resultado["cancelados"])

    def test_guardiao_substituivel_afeta_pleito(self):
        caso = self.abrir_caso()
        teo = self.pleito_de(caso, "P-TEO")
        self.assertEqual(teo.guardiao_id, "P-VER")
        self.cart.substituir_guardiao(self.p("P-OTA"), self.CONTA1, "P-VER", "P-IVO", "substituição")
        self.assertEqual(self.repo.pleito(teo.id).guardiao_id, "P-IVO")
        self.assertIn("P-IVO", self.repo.conta(self.CONTA1).guardianes)

    def test_testemunha_nao_pode_ser_beneficiario(self):
        with self.assertRaises(ErroRegraNegocio):
            self.cart.definir_testemunhas(self.p("P-OTA"), self.CONTA1, ["P-MAR", "P-RUI", "P-NAD"])

    def test_percentual_zero_ou_negativo_rejeitado(self):
        with self.assertRaises(ErroRegraNegocio):
            self.cart.indicar_beneficiarios(self.p("P-OTA"), self.CONTA1,
                                            [{"pessoa_id": "P-MAR", "percentual": "100"},
                                             {"pessoa_id": "P-TEO", "percentual": "0"}], "zero")