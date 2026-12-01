"""Concorrência: confirmações simultâneas, execução única, contestação e revogação."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from src.nucleo.erros import ErroCartorio
from src.nucleo.estados import EstadoCaso, EstadoPleito
from src.testes.base import BaseTeste


def _tentar(fn, *args, **kwargs):
    try:
        return ("ok", fn(*args, **kwargs))
    except ErroCartorio as exc:
        return ("erro", str(exc))


class TesteConcorrencia(BaseTeste):
    def test_confirmacoes_simultaneas_da_mesma_pessoa(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        with ThreadPoolExecutor(max_workers=12) as pool:
            resultados = list(pool.map(lambda _: _tentar(self.cart.confirmar_vinculo, self.p("P-CEL"), marina.id),
                                       range(24)))
        self.assertTrue(all(status == "ok" for status, _ in resultados))
        ids = {objeto.id for _, objeto in resultados}
        self.assertEqual(len(ids), 1)
        self.assertEqual(len(self.repo.pleito(marina.id).confirmacoes), 1)

    def test_confirmacoes_simultaneas_de_pessoas_distintas(self):
        caso = self.abrir_caso()
        marina = self.pleito_de(caso, "P-MAR")
        testemunhas = ["P-CEL", "P-RUI", "P-NAD"] * 6
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(lambda t: _tentar(self.cart.confirmar_vinculo, self.p(t), marina.id), testemunhas))
        self.assertEqual(len({c.testemunha_id for c in self.repo.pleito(marina.id).confirmacoes}), 3)

    def test_apenas_uma_execucao_com_muitas_threads(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        with ThreadPoolExecutor(max_workers=16) as pool:
            resultados = list(pool.map(lambda _: _tentar(self.cart.executar, self.operador, marina.id), range(20)))
        sucessos = [objeto for status, objeto in resultados if status == "ok"]
        self.assertTrue(sucessos)
        self.assertEqual(len({e.id for e in sucessos}), 1)
        self.assertEqual(len(self.repo.execucoes), 1)
        self.assertEqual(self.repo.pleito(marina.id).estado, EstadoPleito.EXECUTADO)

    def test_chave_idempotente_devolve_a_mesma_execucao(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        primeira = self.cart.executar(self.operador, marina.id, "CHAVE-FIXA-1")
        segunda = self.cart.executar(self.operador, marina.id, "CHAVE-FIXA-1")
        self.assertEqual(primeira.id, segunda.id)
        self.assertEqual(len(self.repo.execucoes), 1)

    def test_contestacao_concorrente_com_execucao(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        tarefas = [lambda: _tentar(self.cart.executar, self.operador, marina.id),
                   lambda: _tentar(self.cart.contestar, self.p("P-NAD"), marina.id, "discordo")]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda f: f(), tarefas * 6))
        pleito = self.repo.pleito(marina.id)
        self.assertLessEqual(len(self.repo.execucoes), 1)
        self.assertIn(pleito.estado, (EstadoPleito.EXECUTADO, EstadoPleito.SUSPENSO))
        if pleito.estado == EstadoPleito.SUSPENSO:
            self.assertFalse(self.repo.execucoes)

    def test_revogacao_concorrente_com_execucao(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"))
        tarefas = [lambda: _tentar(self.cart.executar, self.operador, marina.id),
                   lambda: _tentar(self.cart.prova_de_vida, self.p("P-OTA"), self.CONTA1, "titular vivo")]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda f: f(), tarefas * 5))
        pleito = self.repo.pleito(marina.id)
        self.assertLessEqual(len(self.repo.execucoes), 1)
        self.assertIn(pleito.estado, (EstadoPleito.EXECUTADO, EstadoPleito.CANCELADO))
        if pleito.estado == EstadoPleito.CANCELADO:
            self.assertFalse(self.repo.execucoes)
            self.assertEqual(self.repo.caso(caso.id).estado, EstadoCaso.CANCELADO)

    def test_execucoes_de_pleitos_diferentes_nao_se_atropelam(self):
        caso = self.abrir_caso()
        marina = self.aprovar_e_escolher(self.pleito_de(caso, "P-MAR"), "RESGATE")
        teo = self.aprovar_e_escolher(self.pleito_de(caso, "P-TEO"), "PORTABILIDADE")
        with ThreadPoolExecutor(max_workers=8) as pool:
            resultados = list(pool.map(lambda p: _tentar(self.cart.executar, self.operador, p),
                                       [marina.id, teo.id] * 4))
        self.assertEqual(len(self.repo.execucoes), 2)
        self.assertEqual(len({e.id for status, e in resultados if status == "ok"}), 2)
        self.assertEqual(self.repo.conta(self.CONTA1).quantidade, 0)