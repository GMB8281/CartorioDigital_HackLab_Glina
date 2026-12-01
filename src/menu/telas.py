"""Telas do CLI agrupadas por assunto (conta, caso, administração)."""
from __future__ import annotations

import os
from functools import wraps

from src.menu import interface as ui
from src.nucleo.erros import ErroCartorio
from src.nucleo.modelos import CANAIS_CONTATO, TIPOS_DOCUMENTO, TIPOS_SAIDA
from src.nucleo.utilitarios import dinheiro, percentual
from src.regras.motor import resumo
from src.seguranca.papeis import linhas_matriz


def acao(fn):
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        try:
            return fn(self, *args, **kwargs)
        except ErroCartorio as exc:
            ui.erro(str(exc))
        except (EOFError, KeyboardInterrupt):
            ui.aviso("operação cancelada")
    return wrapper


class Seletores:
    def __init__(self, app):
        self.app = app
        self.cart = app.cartorio
        self.repo = app.repo

    @property
    def ator(self):
        return self.app.ator

    def conta(self, rotulo="Escolha a conta"):
        return ui.escolher(rotulo, [(c.id, f"{c.produto} — {self.repo.pessoa(c.titular_id).nome} [{c.estado}]")
                                    for c in self.repo.contas])

    def pleito(self, rotulo="Escolha o pleito"):
        return ui.escolher(rotulo, [(p.id, f"{self.repo.pessoa(p.beneficiario_id).nome} "
                                          f"{percentual(p.percentual)} {p.jurisdicao} [{p.estado}]")
                                    for p in self.repo.pleitos])

    def pessoa(self, rotulo="Escolha a pessoa", papel=None):
        pessoas = [p for p in self.repo.pessoas if p.id != "P-SIS" and (papel is None or papel in p.papeis)]
        return ui.escolher(rotulo, [(p.id, f"{p.nome} ({'/'.join(p.papeis)}, {p.jurisdicao}, {p.idade}a)")
                                    for p in pessoas])

    def mostrar_parecer(self, pleito):
        parecer = pleito.parecer
        if not parecer:
            ui.aviso("sem parecer")
            return
        ui.subtitulo(f"Parecer {pleito.id} v{parecer.versao} — {parecer.resultado}")
        ui.tabela(["Item", "Descrição", "OK", "Origem", "Detalhe"],
                  [[i.codigo, i.descricao, "sim" if i.cumprido else "NÃO", i.origem, i.detalhe]
                   for i in parecer.itens])
        ui.paragrafo("Justificativa: " + parecer.justificativa)
        ui.paragrafo(f"Destino: {parecer.destino} | saídas: {', '.join(parecer.saidas_permitidas)}")
        if parecer.revisao:
            ui.paragrafo(f"Revisão humana: {parecer.revisao['decisao']} por {parecer.revisao['analista_id']}")

    def mostrar_simulacao(self, simulacao):
        ui.tabela(["Campo", "Valor"], [
            ["Saída", simulacao["tipo"]],
            ["Quantidade", simulacao["quantidade"]],
            ["Preço médio", dinheiro(simulacao["cotacao"]["preco_medio"])],
            ["Valor bruto", dinheiro(simulacao["valor_bruto"])],
            ["Penalidade", dinheiro(simulacao["penalidade"])],
            ["Taxa", dinheiro(simulacao["taxa"])],
            ["Líquido", dinheiro(simulacao["valor_liquido"])],
            ["Destino", simulacao["destino"]],
            ["Liquidez integral", "sim" if simulacao["cotacao"]["integral"] else "NÃO"],
        ])
        detalhe = simulacao["penalidade_detalhe"]
        ui.paragrafo(f"Fórmula ({detalhe['clausula']}): {detalhe['formula']}")
        ui.paragrafo("Explicação: " + detalhe["explicacao"])
        for memoria in detalhe["memoria"]:
            ui.paragrafo("  · " + memoria)
        for aviso_ in simulacao["avisos"]:
            ui.aviso(aviso_)


class TelasConta(Seletores):
    @acao
    def indicar(self):
        conta_id = self.conta()
        if not conta_id:
            return
        beneficiarios, total = [], 0
        while True:
            pessoa_id = self.pessoa("Beneficiário", "BENEFICIARIO")
            if not pessoa_id:
                break
            pct = ui.ler_decimal("percentual")
            beneficiarios.append({"pessoa_id": pessoa_id, "percentual": pct,
                                  "parentesco": ui.ler_texto("parentesco", "", False)})
            total += pct
            ui.aviso(f"soma parcial: {total}%")
            if not ui.sim_nao("adicionar outro"):
                break
        motivo = ui.ler_texto("motivo da versão", "Alteração pelo titular")
        ok_, versao = ui.executar(self.cart.indicar_beneficiarios, self.ator, conta_id, beneficiarios, motivo)
        if ok_:
            ui.ok(f"instruções v{versao.numero} registradas (hash {versao.hash_conteudo[:12]})")

    @acao
    def revogar(self):
        conta_id = self.conta()
        if not conta_id:
            return
        versao = self.repo.versao_ativa(self.repo.conta(conta_id))
        pessoa_id = ui.escolher("Quem revogar", [(i.pessoa_id, f"{i.pessoa_id} {percentual(i.percentual)}")
                                                for i in versao.beneficiarios if i.status == "ATIVA"])
        if not pessoa_id:
            return
        ui.aviso("redistribua 100% entre os demais")
        redistribuicao = []
        for indicacao in versao.beneficiarios:
            if indicacao.status == "ATIVA" and indicacao.pessoa_id != pessoa_id:
                pct = ui.ler_decimal(f"novo % de {indicacao.pessoa_id}", indicacao.percentual)
                redistribuicao.append({"pessoa_id": indicacao.pessoa_id, "percentual": pct})
        motivo = ui.ler_texto("motivo da revogação", "Titular revogou a indicação anterior")
        ok_, nova = ui.executar(self.cart.revogar_indicacao, self.ator, conta_id, pessoa_id, motivo, redistribuicao)
        if ok_:
            ui.ok(f"v{nova.numero} criada revogando {pessoa_id}")

    @acao
    def historico(self):
        conta_id = self.conta()
        if not conta_id:
            return
        ok_, versoes = ui.executar(self.cart.historico_instrucoes, self.ator, conta_id)
        if not ok_:
            return
        for versao in versoes:
            ui.subtitulo(f"v{versao.numero} {'(ATIVA)' if versao.ativa else ''} — {versao.motivo}")
            ui.tabela(["Beneficiário", "%", "Parentesco", "Status"],
                      [[i.pessoa_id, percentual(i.percentual), i.parentesco, i.status]
                       for i in versao.beneficiarios])
            ui.paragrafo(f"criada em {versao.criada_em} por {versao.criada_por} | "
                         f"revoga v{versao.revoga_versao} | hash {versao.hash_conteudo[:16]}")

    @acao
    def prova_de_vida(self):
        conta_id = self.conta()
        if not conta_id:
            return
        observacao = ui.ler_texto("observação", "Titular vivo e internado; evento comunicado por engano")
        ok_, resultado = ui.executar(self.cart.prova_de_vida, self.ator, conta_id, observacao)
        if ok_:
            ui.ok(f"caso cancelado: {resultado}")

    @acao
    def guardianes(self):
        conta_id = self.conta()
        if not conta_id:
            return
        conta = self.repo.conta(conta_id)
        ui.tabela(["Guardiões atuais"], [[g] for g in conta.guardianes])
        antigo = ui.escolher("Substituir qual", [(g, g) for g in conta.guardianes]) or ""
        novo = self.pessoa("Novo guardião", "GUARDIAO")
        if not novo:
            return
        ok_, _ = ui.executar(self.cart.substituir_guardiao, self.ator, conta_id, antigo, novo,
                             ui.ler_texto("motivo", "Substituição de guardião"))
        if ok_:
            ui.ok("guardião substituído e pleitos reavaliados")

    @acao
    def testemunhas(self):
        conta_id = self.conta()
        if not conta_id:
            return
        ids = []
        for indice in range(3):
            pessoa_id = self.pessoa(f"Pessoa de confiança {indice + 1}/3", "TESTEMUNHA")
            if pessoa_id:
                ids.append(pessoa_id)
        ok_, _ = ui.executar(self.cart.definir_testemunhas, self.ator, conta_id, ids)
        if ok_:
            ui.ok(f"pool definido: {ids}")


class TelasCaso(Seletores):
    @acao
    def comunicar(self):
        conta_id = self.conta("Conta do titular falecido (fictício)")
        if not conta_id:
            return
        data = ui.ler_texto("data do evento (AAAA-MM-DD)", "2026-10-28")
        canal = ui.escolher("Canal", [(c, c) for c in CANAIS_CONTATO]) or "ASSESSOR"
        relato = ui.ler_texto("relato", "Óbito comunicado pela família via assessor")
        ok_, caso = ui.executar(self.cart.comunicar_evento, self.ator, conta_id, data, canal, relato)
        if ok_:
            ui.ok(f"caso {caso.id} aberto com {len(caso.pleitos)} pleito(s); regra fixada {caso.versoes_regra}")

    @acao
    def localizar(self):
        pleito_id = self.pleito("Beneficiário a localizar")
        if not pleito_id:
            return
        canal = ui.escolher("Canal de contato", [(c, c) for c in CANAIS_CONTATO]) or "TELEFONE"
        ok_, _ = ui.executar(self.cart.localizar_beneficiario, self.ator, pleito_id, canal,
                             ui.ler_texto("mensagem", "Você foi indicado; procure o cartório digital"))
        if ok_:
            ui.ok("beneficiário localizado e notificado")

    @acao
    def anexar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        tipo = ui.escolher("Tipo de documento", [(t, t) for t in TIPOS_DOCUMENTO
                                                if t not in ("COMUNICACAO_EVENTO", "ATESTADO_OBITO_FICTICIO")])
        if not tipo:
            return
        campos = {}
        if tipo == "PROVA_IDENTIDADE":
            campos["forcar_score"] = ui.ler_texto("score simulado (0..1)", "0.95")
        if tipo == "COMPROVACAO_VINCULO":
            campos["vinculo"] = ui.ler_texto("vínculo declarado", "filho(a) do titular")
        if tipo == "AUTORIZACAO_LOCAL":
            campos["representante"] = ui.ler_texto("representante local fictício", "Escritório Local Lab")
        ok_, doc = ui.executar(self.cart.anexar_documento, self.ator, pleito_id, tipo, campos)
        if ok_:
            ui.ok(f"documento {doc.id} emitido (hash {doc.hash_conteudo[:12]}) — aguarda conferência")

    @acao
    def conferir(self):
        pendentes = [d for d in self.repo.documentos if d.autenticidade == "NAO_VERIFICADA"]
        doc_id = ui.escolher("Documento a conferir", [(d.id, f"{d.tipo} emitido por {d.emitente_id}")
                                                     for d in pendentes])
        if not doc_id:
            return
        resultado = ui.escolher("Resultado", [("VERIFICADA", "autêntico"), ("SUSPEITA", "suspeito")])
        ok_, _ = ui.executar(self.cart.conferir_documento, self.ator, doc_id, resultado,
                             ui.ler_texto("observação", "conferência documental fictícia", False))
        if ok_:
            ui.ok(f"documento {doc_id}: {resultado}")

    @acao
    def confirmar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        ok_, confirmacao = ui.executar(self.cart.confirmar_vinculo, self.ator, pleito_id,
                                       ui.ler_texto("declaração", "Confirmo o vínculo declarado", False))
        if ok_:
            pleito = self.repo.pleito(pleito_id)
            ui.ok(f"confirmação {confirmacao.id} | distintas: "
                  f"{len({c.testemunha_id for c in pleito.confirmacoes})} | "
                  f"prazo fim: {pleito.prazo_contestacao_fim}")

    @acao
    def contestar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        ok_, contestacao = ui.executar(self.cart.contestar, self.ator, pleito_id,
                                       ui.ler_texto("motivo", "Discordo da divisão indicada"),
                                       ui.sim_nao("natureza judicial"))
        if ok_:
            ui.ok(f"contestação {contestacao.id} registrada — pleito suspenso")

    @acao
    def resolver_contestacao(self):
        itens = [(c.id, f"{c.id} pleito {p.id} [{c.estado}] {c.motivo}")
                 for p in self.repo.pleitos for c in p.contestacoes if c.estado in ("ABERTA", "JUDICIAL")]
        contestacao_id = ui.escolher("Contestação", itens)
        if not contestacao_id:
            return
        ok_, _ = ui.executar(self.cart.resolver_contestacao, self.ator, contestacao_id,
                             ui.sim_nao("procedente (nega o pleito)"),
                             ui.ler_texto("decisão humana recebida", "Decisão registrada de processo externo"))
        if ok_:
            ui.ok("contestação decidida")

    @acao
    def designar_guardiao(self):
        pleito_id = self.pleito("Pleito de menor")
        if not pleito_id:
            return
        guardiao = self.pessoa("Guardião", "GUARDIAO")
        if not guardiao:
            return
        ok_, _ = ui.executar(self.cart.designar_guardiao, self.ator, pleito_id, guardiao)
        if ok_:
            ui.ok("guardião designado; termo aguarda conferência")

    @acao
    def parecer(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        ok_, _ = ui.executar(self.cart.gerar_parecer, self.ator, pleito_id)
        if ok_:
            self.mostrar_parecer(self.repo.pleito(pleito_id))

    @acao
    def revisar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        decisao = ui.escolher("Decisão", [("APROVADO", "aprovar"), ("NEGADO", "negar"),
                                         ("PEDIR_DOCUMENTOS", "pedir mais documentos")])
        if not decisao:
            return
        ok_, _ = ui.executar(self.cart.revisar_parecer, self.ator, pleito_id, decisao,
                             ui.ler_texto("parecer humano", "Revisão de compliance fictícia"))
        if ok_:
            self.mostrar_parecer(self.repo.pleito(pleito_id))

    @acao
    def escalar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        ok_, _ = ui.executar(self.cart.escalar_judiciario, self.ator, pleito_id,
                             ui.ler_texto("motivo", "Conflito de leis exige análise jurídica humana"))
        if ok_:
            ui.ok("pleito suspenso para avaliação humana")

    @acao
    def simular(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        tipo = ui.escolher("Saída", [(t, t) for t in TIPOS_SAIDA])
        if not tipo:
            return
        ok_, simulacao = ui.executar(self.cart.simular_saida, self.ator, pleito_id, tipo)
        if ok_:
            self.mostrar_simulacao(simulacao)

    @acao
    def escolher_saida(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        tipo = ui.escolher("Saída", [(t, t) for t in TIPOS_SAIDA])
        if not tipo:
            return
        ok_, doc = ui.executar(self.cart.escolher_saida, self.ator, pleito_id, tipo)
        if ok_:
            ui.ok(f"termo {doc.id} emitido — precisa ser conferido antes da execução")

    @acao
    def executar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        chave = ui.ler_texto("chave de idempotência (vazio = automática)", "", False) or None
        ok_, execucao = ui.executar(self.cart.executar, self.ator, pleito_id, chave)
        if ok_:
            ui.tabela(["Execução", "Tipo", "Bruto", "Penalidade", "Taxa", "Líquido", "Destino"],
                      [[execucao.id, execucao.tipo, dinheiro(execucao.valor_bruto),
                        dinheiro(execucao.penalidade), dinheiro(execucao.taxa),
                        dinheiro(execucao.valor_liquido), execucao.destino]])
            ui.paragrafo(f"Conta destino: {execucao.conta_destino_id or '-'} | chave {execucao.chave_idempotencia}")

    @acao
    def detalhar(self):
        pleito_id = self.pleito()
        if not pleito_id:
            return
        pleito = self.repo.pleito(pleito_id)
        ui.tabela(["Campo", "Valor"], [
            ["Pleito", pleito.id], ["Caso", pleito.caso_id], ["Conta", pleito.conta_id],
            ["Beneficiário", pleito.beneficiario_id], ["Percentual", percentual(pleito.percentual)],
            ["Jurisdição", pleito.jurisdicao], ["Estado", pleito.estado],
            ["Menor / guardião", f"{pleito.menor} / {pleito.guardiao_id}"],
            ["Ciente", pleito.ciente], ["Prazo contestação fim", pleito.prazo_contestacao_fim],
            ["Escolha / execução", f"{pleito.escolha} / {pleito.execucao_id}"],
            ["Regra fixada", pleito.versoes_regra],
        ])
        ui.tabela(["Documento", "Tipo", "Autenticidade", "Conferente"],
                  [[d.id, d.tipo, d.autenticidade, d.conferido_por] for d in
                   self.repo.documentos_do_pleito(pleito)])
        ui.tabela(["Confirmação", "Testemunha", "Instante"],
                  [[c.id, c.testemunha_id, c.instante] for c in pleito.confirmacoes])
        ui.tabela(["Contestação", "Autor", "Estado", "Motivo"],
                  [[c.id, c.autor_id, c.estado, c.motivo] for c in pleito.contestacoes])
        ok_, regra = ui.executar(self.cart.regra_do_pleito, self.ator, pleito_id)
        if ok_:
            ui.subtitulo("Regra efetiva consolidada")
            ui.tabela(["Campo", "Valor"], resumo(regra))
        self.mostrar_parecer(pleito)


class TelasAdmin(Seletores):
    @acao
    def jurisdicoes(self):
        ok_, linhas = ui.executar(self.cart.listar_jurisdicoes, self.ator)
        if ok_:
            ui.tabela(["Código", "Nome", "Versão", "Conf.", "Prazo h", "Revisão", "Bloqueio", "Saídas"],
                      [[l["codigo"], l["nome"], l["versao"], l["confirmacoes"], l["prazo_horas"],
                        l["revisao_humana"], l["bloqueio_direto"], ",".join(l["saidas"])] for l in linhas])

    @acao
    def importar(self):
        padrao = os.path.join(self.app.diretorio, "regras_exemplo", "CER.json")
        caminho = ui.ler_texto("caminho do JSON", padrao)
        ok_, regra = ui.executar(self.cart.importar_jurisdicao, self.ator, caminho)
        if ok_:
            ui.ok(f"{regra['codigo']}@{regra['versao']} importada — nenhum código alterado")

    @acao
    def criar(self):
        dados = {
            "codigo": ui.ler_texto("código (3 letras)").upper(),
            "nome": ui.ler_texto("nome fictício"),
            "versao": ui.ler_texto("versão", "2026.11.1"),
            "confirmacoes_independentes": ui.ler_int("confirmações distintas", 2, 1, 5),
            "prazo_contestacao_horas": ui.ler_int("prazo de contestação (h)", 48, 0),
            "exige_revisao_humana": ui.sim_nao("exige revisão humana"),
            "bloqueia_recebimento_direto": ui.sim_nao("veda recebimento direto"),
            "permite_resgate": ui.sim_nao("permite resgate", True),
            "permite_portabilidade": ui.sim_nao("permite portabilidade", True),
            "idade_maioridade": ui.ler_int("maioridade", 18, 0),
            "penalidade": {"modo": "FORMULA",
                           "expressao": ui.ler_texto("fórmula", "valor_bruto * 0.02"),
                           "explicacao": "Fórmula fictícia criada no menu"},
            "clausulas": [{"id": "NOVA-ART-1", "campo": "confirmacoes_independentes",
                           "texto": "Cláusula fictícia criada pelo operador do laboratório."}],
        }
        ok_, regra = ui.executar(self.cart.criar_jurisdicao, self.ator, dados)
        if ok_:
            ui.ok(f"jurisdição {regra['codigo']} criada e gravada em JSON")

    @acao
    def repinar(self):
        pleito_id = self.pleito("Pleito a reavaliar com regra mais recente")
        if not pleito_id:
            return
        ok_, _ = ui.executar(self.cart.atualizar_versao_regra, self.ator, pleito_id)
        if ok_:
            ui.ok("versão repinada (revisão humana anterior invalidada)")
            self.mostrar_parecer(self.repo.pleito(pleito_id))

    @acao
    def mercado(self):
        conta_id = self.conta()
        if not conta_id:
            return
        ok_, livro = ui.executar(self.cart.livro_ofertas, self.ator, conta_id)
        if ok_:
            ui.tabela(["Oferta", "Preço", "Quantidade", "Contraparte"],
                      [[o.id, dinheiro(o.preco), o.quantidade, o.contraparte] for o in livro])
        quantidade = ui.ler_decimal("quantidade para cotar", "10")
        ok_, cotacao = ui.executar(self.cart.cotar, self.ator, conta_id, quantidade)
        if ok_:
            ui.tabela(["Integral", "Bruto", "Preço médio", "Faltante"],
                      [[cotacao["integral"], dinheiro(cotacao["bruto"]),
                        dinheiro(cotacao["preco_medio"]), cotacao["faltante"]]])

    @acao
    def repor(self):
        conta_id = self.conta()
        if not conta_id:
            return
        conta = self.repo.conta(conta_id)
        oferta = {"ativo_id": conta.ativo_id, "preco": ui.ler_decimal("preço", conta.preco_emissao),
                  "quantidade": ui.ler_decimal("quantidade", "50"),
                  "contraparte": ui.ler_texto("contraparte", "Mesa simulada extra"),
                  "jurisdicao": conta.jurisdicao}
        ok_, _ = ui.executar(self.cart.repor_liquidez, self.ator, [oferta])
        if ok_:
            ui.ok("liquidez reposta")

    @acao
    def auditoria(self):
        limite = ui.ler_int("quantos registros", 20, 1)
        ok_, registros = ui.executar(self.cart.ler_trilha, self.ator, {"limite": limite})
        if ok_:
            ui.tabela(["Seq", "Instante", "Ação", "Ator", "Pleito", "De → Para", "Regra"],
                      [[r.get("seq"), r.get("instante"), r.get("acao"), r.get("ator_id", "(redigido)"),
                        r.get("pleito_id"), f"{r.get('estado_anterior')} → {r.get('estado_novo')}",
                        r.get("versao_regra")] for r in registros])
        ok_, resultado = ui.executar(self.cart.verificar_trilha, self.ator)
        if ok_:
            ui.ok(f"integridade: {'OK' if resultado['integra'] else 'FALHA'} | {resultado}")

    @acao
    def exportar(self):
        destino = os.path.join(self.app.diretorio, "exportacoes", "trilha-redigida.jsonl")
        ok_, caminho = ui.executar(self.cart.exportar_auditoria, self.ator, destino, True)
        if ok_:
            ui.ok(f"trilha redigida exportada: {caminho}")
        casos = [(c.id, f"{c.id} [{c.estado}]") for c in self.repo.casos]
        caso_id = ui.escolher("Exportar relatório do caso", casos)
        if caso_id:
            ok_, caminho = ui.executar(self.cart.exportar_relatorio_caso, self.ator, caso_id,
                                       os.path.join(self.app.diretorio, "exportacoes", f"caso-{caso_id}.md"))
            if ok_:
                ui.ok(f"relatório: {caminho}")

    @acao
    def tempo(self):
        horas = ui.ler_int("avançar horas", 49, 0)
        ok_, instante = ui.executar(self.cart.avancar_tempo, horas, 0, self.ator)
        if ok_:
            ui.ok(f"relógio simulado agora: {instante}")

    @acao
    def matriz(self):
        ui.tabela(["Operação", "Papéis", "Descrição"], linhas_matriz())

    @acao
    def painel(self):
        ok_, painel = ui.executar(self.cart.painel, self.ator)
        if not ok_:
            return
        ui.subtitulo(f"Painel — {painel['instante']}")
        ui.tabela(["Conta", "Titular", "Jur.", "Estado", "Qtd", "%", ], painel["contas"])
        ui.subtitulo("Casos")
        ui.tabela(["Caso", "Conta", "Estado", "Pleitos", "Canal"], painel["casos"])
        ui.subtitulo("Pleitos")
        ui.tabela(["Pleito", "Caso", "Beneficiário", "%", "Jur.", "Estado", "Parecer", "Execução"],
                  painel["pleitos"])
        ui.subtitulo("Execuções")
        ui.tabela(["Execução", "Pleito", "Tipo", "Líquido", "Destino"], painel["execucoes"])