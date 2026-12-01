"""Máquina de jurisdições: parecer, prazo, país novo, versões, penalidade, custódia."""
from __future__ import annotations

from decimal import Decimal

from src.nucleo.erros import ErroConfiguracao, ErroRegraNegocio
from src.nucleo.estados import EstadoConta, EstadoPleito
from src.regras.penalidade import calcular
from src.testes.base import BaseTeste


class TesteRegras(BaseTeste):
    def test_jurisdicao_a_aprova_com_duas_confirmacoes_e_prazo(self):
        caso = self.abrir_caso()
        marina = self.preparar(self.pleito_de(caso, "P-MAR"))
        self.assertEqual(marina.parecer.resultado, "APROVADO")
        self.assertEqual(marina.estado, EstadoPleito.APROVADO)
        self.assertEqual(marina.parecer.destino, "DIRETO_BENEFICIARIO")

    def test_jurisdicao_b_fica_pendente_sem_revisao_mesmo_com_duas_confirmacoes(self):
        caso = self.abrir_caso()
        teo = self.preparar(self.pleito_de(caso, "P-TEO"), revisar=False)
        self.assertEqual(len({c.testemunha_id for c in teo.confirmacoes}), 2)
        self.assertEqual(teo.parecer.resultado, "PENDENTE_REVISAO")
        self.assertEqual(teo.estado, EstadoPleito.AGUARDANDO_REVISAO)
        self.assertIn("BOR-ART-4", teo.parecer.justificativa)
        self.cart.revisar_parecer(self.analista, teo.id, "APROVADO", "revisão fictícia")
        self.assertEqual(self.repo.pleito(teo.id).parecer.resultado, "APROVADO")

    def test_mesma_testemunha_duas_vezes_nao_conta_como_duas(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        primeira = self.cart.confirmar_vinculo(self.p("P-CEL"), marina.id)
        segunda = self.cart.confirmar_vinculo(self.p("P-CEL"), marina.id)
        self.assertEqual(primeira.id, segunda.id)
        self.assertEqual(len(self.repo.pleito(marina.id).confirmacoes), 1)

    def test_prazo_de_contestacao_impede_executar_antes(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        self.cart.avancar_tempo(horas=-73)  # volta o relógio para antes do fim do prazo
        with self.assertRaises(ErroRegraNegocio):
            self.cart.executar(self.operador, marina.id)
        self.cart.avancar_tempo(horas=74)
        execucao = self.cart.executar(self.operador, marina.id)
        self.assertEqual(self.repo.pleito(marina.id).estado, EstadoPleito.EXECUTADO)
        self.assertGreater(execucao.valor_liquido, Decimal("0"))

    def test_pais_novo_entra_sem_reprogramar(self):
        self.assertFalse(self.app.catalogo.existe("CER"))
        regra = self.cart.importar_jurisdicao(self.admin, self.caminho_exemplo_cer())
        self.assertEqual(regra["codigo"], "CER")
        caso = self.abrir_caso(self.CONTA2)
        lia = self.pleito_de(caso, "P-LIA")
        efetiva = self.cart.regra_do_pleito(self.analista, lia.id)
        self.assertEqual(efetiva["confirmacoes_independentes"], 3)
        self.assertEqual(efetiva["saidas_permitidas"], ["PORTABILIDADE"])
        self.assertEqual(efetiva["prazo_contestacao_horas"], 72)  # max(72 BOR, 24 CER)

    def test_jurisdicao_desconhecida_impede_abertura_do_caso(self):
        with self.assertRaises(ErroConfiguracao):
            self.abrir_caso(self.CONTA2)
        self.assertEqual(self.repo.conta(self.CONTA2).estado, EstadoConta.ATIVA)
        self.assertFalse(self.repo.casos)  # nada de estado parcial

    def test_versao_da_regra_fica_fixada_no_pleito(self):
        self.importar_cer()
        caso = self.abrir_caso(self.CONTA2)
        lia = self.pleito_de(caso, "P-LIA")
        nova = dict(self.app.catalogo.atual("CER"))
        nova["versao"] = "2026.12.1"
        nova["confirmacoes_independentes"] = 2
        self.cart.criar_jurisdicao(self.admin, nova)
        self.assertEqual(self.cart.regra_do_pleito(self.analista, lia.id)["confirmacoes_independentes"], 3)
        self.cart.atualizar_versao_regra(self.analista, lia.id)
        self.assertEqual(self.cart.regra_do_pleito(self.analista, lia.id)["confirmacoes_independentes"], 2)

    def test_penalidade_escada_e_formula(self):
        regra = self.app.catalogo.atual("AUR")
        regra["origens"] = {"penalidade": "AUR-ART-7"}
        regra["penalidade_adicional_percentual"] = Decimal("0")
        alto = calcular(regra, {"valor_bruto": Decimal("10000"), "dias_restantes": 900})
        baixo = calcular(regra, {"valor_bruto": Decimal("10000"), "dias_restantes": 100})
        self.assertEqual(alto["valor"], Decimal("400.00"))
        self.assertEqual(baixo["valor"], Decimal("100.00"))
        boreal = self.app.catalogo.atual("BOR")
        boreal["origens"] = {"penalidade": "BOR-ART-7"}
        boreal["penalidade_adicional_percentual"] = Decimal("0")
        self.assertEqual(calcular(boreal, {"valor_bruto": Decimal("10000")})["valor"], Decimal("380.00"))

    def test_menor_sem_guardiao_fica_pendente(self):
        caso = self.abrir_caso()
        teo = self.pleito_de(caso, "P-TEO")
        self.repo.pleito(teo.id).guardiao_id = None  # simula ausência de guardião
        teo = self.preparar(self.repo.pleito(teo.id))
        self.assertEqual(teo.parecer.resultado, "PENDENTE_DOCUMENTOS")
        self.assertIn("MENOR-GUARD", teo.parecer.pendentes())

    def test_bloqueio_de_recebimento_direto_gera_custodia(self):
        caso = self.abrir_caso()
        teo = self.aprovar_e_escolher(self.pleito_de(caso, "P-TEO"), "PORTABILIDADE")
        execucao = self.cart.executar(self.operador, teo.id)
        destino = self.repo.conta(execucao.conta_destino_id)
        self.assertEqual(destino.estado, EstadoConta.BLOQUEADA_CUSTODIA)
        self.assertEqual(destino.titular_id, teo.guardiao_id)
        self.assertEqual(execucao.destino, "CUSTODIA_LOCAL_REPRESENTANTE")
        self.assertEqual(execucao.penalidade, Decimal("0.00"))

    def test_saida_vedada_pela_jurisdicao(self):
        self.importar_cer()
        caso = self.abrir_caso(self.CONTA2)
        lia = self.preparar(self.pleito_de(caso, "P-LIA"))
        with self.assertRaises(ErroRegraNegocio):
            self.cart.escolher_saida(self.p("P-LIA"), lia.id, "RESGATE")

    def test_documento_suspeito_derruba_parecer_aprovado(self):
        caso = self.abrir_caso()
        marina = self.preparar(self.pleito_de(caso, "P-MAR"))
        documento = next(d for d in self.repo.documentos_do_pleito(marina) if d.tipo == "COMPROVACAO_VINCULO")
        self.cart.conferir_documento(self.analista, documento.id, "SUSPEITA", "documento duvidoso")
        self.assertEqual(self.repo.pleito(marina.id).parecer.resultado, "PENDENTE_DOCUMENTOS")

    def test_liquidez_insuficiente_nao_executa_parcial(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        for oferta in list(self.repo.ofertas):
            if oferta.ativo_id == self.repo.conta(self.CONTA1).ativo_id:
                oferta.quantidade = Decimal("1")
        from src.nucleo.erros import ErroMercado
        with self.assertRaises(ErroMercado):
            self.cart.executar(self.operador, marina.id)
        self.assertEqual(self.repo.pleito(marina.id).estado, EstadoPleito.APROVADO)
        self.assertFalse(self.repo.execucoes)