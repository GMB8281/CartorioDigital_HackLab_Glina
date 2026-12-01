"""Menu principal com troca de ator (login simulado) e submenus por assunto."""
from __future__ import annotations

from src.menu import interface as ui
from src.menu.telas import TelasAdmin, TelasCaso, TelasConta
from src.nucleo.utilitarios import dinheiro


class MenuPrincipal:
    def __init__(self, app):
        self.app = app
        self.conta = TelasConta(app)
        self.caso = TelasCaso(app)
        self.admin = TelasAdmin(app)

    def cabecalho(self):
        ator = self.app.ator
        ui.titulo("Cartório digital de sucessão — protótipo fictício")
        ui.paragrafo(f"Ator: {ator.nome} ({ator.id}) | papéis: {', '.join(ator.papeis)} | "
                     f"jurisdição: {ator.jurisdicao}")
        ui.paragrafo(f"Relógio simulado: {self.app.ctx.agora()} | "
                     f"jurisdições: {', '.join(self.app.catalogo.codigos())} | "
                     f"trilha: {len(self.app.trilha.registros)} registros")
        ui.aviso("Dados sintéticos. Regras fictícias de laboratório — não são leis de países reais.")

    def executar(self):
        while True:
            self.cabecalho()
            opcao = ui.menu("Menu principal", [
                ("1", "Trocar de ator (login simulado)"),
                ("2", "Painel: contas, casos, pleitos e execuções"),
                ("3", "Titular: beneficiários / histórico / revogação"),
                ("4", "Titular: prova de vida, guardiões, pessoas de confiança"),
                ("5", "Sucessão: comunicar evento e localizar beneficiário"),
                ("6", "Verificação: documentos, conferência, confirmação 2 de 3"),
                ("7", "Contestação: registrar e decidir (humano)"),
                ("8", "Compliance: parecer, revisão humana, escalar, repinar regra"),
                ("9", "Beneficiário: simular e escolher portabilidade/resgate"),
                ("10", "Operador: executar transferência/resgate"),
                ("11", "Jurisdições: listar, importar país novo, criar"),
                ("12", "Mercado secundário simulado (desafio 9)"),
                ("13", "Auditoria: trilha, integridade, exportação"),
                ("14", "Relógio simulado: avançar tempo"),
                ("15", "Matriz de papéis e permissões"),
                ("16", "Demo automática"),
                ("17", "Rodar testes"),
                ("18", "Salvar estado agora"),
                ("0", "Sair"),
            ])
            try:
                self.rotular(opcao)
            except (EOFError, KeyboardInterrupt):
                break
            if opcao == "0":
                break
            self.app.salvar()
        self.app.salvar()
        ui.ok("estado salvo. Até logo!")

    def rotular(self, opcao):
        if opcao == "1":
            pessoa_id = self.conta.pessoa("Entrar como")
            if pessoa_id:
                self.app.ator = self.app.repo.pessoa(pessoa_id)
                ui.ok(f"sessão: {self.app.ator.nome}")
        elif opcao == "2":
            self.admin.painel()
        elif opcao == "3":
            escolha = ui.menu("Titular", [("1", "Indicar/alterar beneficiários"),
                                          ("2", "Revogar indicação anterior"),
                                          ("3", "Histórico de versões"), ("0", "Voltar")])
            {"1": self.conta.indicar, "2": self.conta.revogar, "3": self.conta.historico}.get(escolha, lambda: None)()
        elif opcao == "4":
            escolha = ui.menu("Titular / análise", [("1", "Prova de vida (cancela o caso)"),
                                                    ("2", "Substituir guardião"),
                                                    ("3", "Definir pessoas de confiança"),
                                                    ("4", "Designar guardião de menor"), ("0", "Voltar")])
            {"1": self.conta.prova_de_vida, "2": self.conta.guardianes,
             "3": self.conta.testemunhas, "4": self.caso.designar_guardiao}.get(escolha, lambda: None)()
        elif opcao == "5":
            escolha = ui.menu("Sucessão", [("1", "Comunicar evento sucessório"),
                                           ("2", "Localizar beneficiário que não sabia"), ("0", "Voltar")])
            {"1": self.caso.comunicar, "2": self.caso.localizar}.get(escolha, lambda: None)()
        elif opcao == "6":
            escolha = ui.menu("Verificação", [("1", "Anexar documento fictício"),
                                              ("2", "Conferir autenticidade"),
                                              ("3", "Confirmar vínculo (testemunha)"),
                                              ("4", "Detalhar pleito"), ("0", "Voltar")])
            {"1": self.caso.anexar, "2": self.caso.conferir, "3": self.caso.confirmar,
             "4": self.caso.detalhar}.get(escolha, lambda: None)()
        elif opcao == "7":
            escolha = ui.menu("Contestação", [("1", "Registrar contestação"),
                                              ("2", "Registrar decisão humana"), ("0", "Voltar")])
            {"1": self.caso.contestar, "2": self.caso.resolver_contestacao}.get(escolha, lambda: None)()
        elif opcao == "8":
            escolha = ui.menu("Compliance", [("1", "Gerar parecer"), ("2", "Revisão humana"),
                                             ("3", "Escalar para jurídico"),
                                             ("4", "Reavaliar com regra mais recente"), ("0", "Voltar")])
            {"1": self.caso.parecer, "2": self.caso.revisar, "3": self.caso.escalar,
             "4": self.admin.repinar}.get(escolha, lambda: None)()
        elif opcao == "9":
            escolha = ui.menu("Beneficiário", [("1", "Simular saída (penalidade explicada)"),
                                               ("2", "Escolher portabilidade/resgate"), ("0", "Voltar")])
            {"1": self.caso.simular, "2": self.caso.escolher_saida}.get(escolha, lambda: None)()
        elif opcao == "10":
            self.caso.executar()
        elif opcao == "11":
            escolha = ui.menu("Jurisdições", [("1", "Listar"), ("2", "Importar JSON (país novo)"),
                                              ("3", "Criar jurisdição assistida"), ("0", "Voltar")])
            {"1": self.admin.jurisdicoes, "2": self.admin.importar, "3": self.admin.criar}.get(escolha, lambda: None)()
        elif opcao == "12":
            escolha = ui.menu("Mercado", [("1", "Livro e cotação"), ("2", "Repor liquidez"), ("0", "Voltar")])
            {"1": self.admin.mercado, "2": self.admin.repor}.get(escolha, lambda: None)()
        elif opcao == "13":
            escolha = ui.menu("Auditoria", [("1", "Ver trilha + integridade"), ("2", "Exportar"), ("0", "Voltar")])
            {"1": self.admin.auditoria, "2": self.admin.exportar}.get(escolha, lambda: None)()
        elif opcao == "14":
            self.admin.tempo()
        elif opcao == "15":
            self.admin.matriz()
        elif opcao == "16":
            from src.menu.demo import executar_demo
            executar_demo(self.app)
        elif opcao == "17":
            import main as entrada
            entrada.rodar_testes()
        elif opcao == "18":
            self.app.salvar()
            ui.ok("estado salvo")
        ui.pausar()