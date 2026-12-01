"""Roteiro automático ponta a ponta — evidência de aceitação do desafio."""
from __future__ import annotations

import os

from src.dados.sementes import CONTA_AUR, CONTA_BOR
from src.menu import interface as ui
from src.nucleo.erros import ErroCartorio
from src.nucleo.utilitarios import dinheiro
from src.regras.motor import resumo


def _esperado(descricao, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ErroCartorio as exc:
        ui.ok(f"bloqueado como esperado — {descricao}: {exc}")
        return None
    ui.erro(f"ATENÇÃO: {descricao} NÃO foi bloqueado")
    return None


def executar_demo(app):
    cart, repo = app.cartorio, app.repo
    p = repo.pessoa
    ui.titulo("Demo automática — cartório digital fictício")
    ui.paragrafo("Família Valença-Rios (Aurória) e Nakamura-Beltrão (Boreália). "
                 "Tempo simulado; prazos de 48/72h avançados em segundos.")

    # ---------------------------------------------------------------- ATO 1
    ui.titulo("Ato 1 — Marina (AUR) resgata; Téo (BOR, menor) porta para custódia")
    caso = cart.comunicar_evento(p("P-BRU"), CONTA_AUR, "2026-10-28", "ASSESSOR",
                                "Óbito de Otávio Valença comunicado pela família")
    ui.ok(f"caso {caso.id} aberto | regra fixada {caso.versoes_regra}")
    pleitos = {pl.beneficiario_id: pl for pl in repo.pleitos_do_caso(caso.id)}
    marina, teo = pleitos["P-MAR"], pleitos["P-TEO"]

    cart.localizar_beneficiario(p("P-BRU"), teo.id, "TELEFONE",
                                "Téo não sabia do investimento; assessor ligou para a família")
    ui.ok(f"Téo localizado (menor={teo.menor}, guardião inicial={teo.guardiao_id})")

    _esperado("alterar beneficiários após início da análise",
              cart.indicar_beneficiarios, p("P-OTA"), CONTA_AUR,
              [{"pessoa_id": "P-MAR", "percentual": "100"}], "tentativa indevida")
    _esperado("percentuais que não somam 100%",
              cart.indicar_beneficiarios, p("P-HAN"), CONTA_BOR,
              [{"pessoa_id": "P-KEN", "percentual": "60"}, {"pessoa_id": "P-LIA", "percentual": "30"}],
              "soma 90%")

    cart.anexar_documento(p("P-MAR"), marina.id, "COMPROVACAO_VINCULO", {"vinculo": "filha"})
    cart.anexar_documento(p("P-MAR"), marina.id, "PROVA_IDENTIDADE", {"forcar_score": "0.95"})
    cart.anexar_documento(p("P-VER"), teo.id, "COMPROVACAO_VINCULO", {"vinculo": "filho menor"})
    cart.anexar_documento(p("P-VER"), teo.id, "PROVA_IDENTIDADE", {"forcar_score": "0.93"})
    cart.anexar_documento(p("P-VER"), teo.id, "AUTORIZACAO_LOCAL", {"representante": "Escritório Boreal Lab"})
    cart.designar_guardiao(p("P-SOF"), teo.id, "P-VER")
    ui.ok("documentos fictícios emitidos + termo de guardião")

    def conferir_tudo(caso_id):
        alvos = [repo.documento(repo.caso(caso_id).documento_evento_id)]
        for pl in repo.pleitos_do_caso(caso_id):
            alvos += repo.documentos_do_pleito(pl)
        for doc in alvos:
            if doc.autenticidade == "NAO_VERIFICADA" and doc.emitente_id != "P-IAR":
                cart.conferir_documento(p("P-IAR"), doc.id, "VERIFICADA", "conferência fictícia")

    conferir_tudo(caso.id)
    ui.ok("conferência documental concluída (autenticidade ≠ validade jurídica)")

    cart.confirmar_vinculo(p("P-CEL"), marina.id)
    cart.confirmar_vinculo(p("P-CEL"), marina.id)  # mesma pessoa: não conta 2×
    cart.confirmar_vinculo(p("P-RUI"), marina.id)
    cart.confirmar_vinculo(p("P-CEL"), teo.id)
    cart.confirmar_vinculo(p("P-NAD"), teo.id)
    conferir_tudo(caso.id)
    ui.ok(f"confirmações distintas: Marina={len({c.testemunha_id for c in marina.confirmacoes})}, "
          f"Téo={len({c.testemunha_id for c in teo.confirmacoes})}")

    cart.gerar_parecer(p("P-SOF"), marina.id)
    cart.gerar_parecer(p("P-SOF"), teo.id)
    ui.aviso(f"antes do prazo: Marina={marina.parecer.resultado}, Téo={teo.parecer.resultado}")
    _esperado("executar antes do prazo de contestação", cart.executar, p("P-DIE"), marina.id)

    cart.avancar_tempo(horas=73)
    cart.gerar_parecer(p("P-SOF"), marina.id)
    cart.gerar_parecer(p("P-SOF"), teo.id)
    ui.ok(f"após 73h: Marina={marina.parecer.resultado} | Téo={teo.parecer.resultado}")
    ui.paragrafo("Téo (BOR): " + teo.parecer.justificativa)

    cart.revisar_parecer(p("P-SOF"), teo.id, "APROVADO",
                         "Revisão humana fictícia: custódia com representante local e guardião")
    ui.ok(f"Téo após revisão: {teo.parecer.resultado} | destino {teo.parecer.destino}")

    ui.subtitulo("Simulação de resgate da Marina (penalidade explicada)")
    simulacao = cart.simular_saida(p("P-MAR"), marina.id, "RESGATE")
    ui.tabela(["Bruto", "Penalidade", "Taxa", "Líquido"],
              [[dinheiro(simulacao["valor_bruto"]), dinheiro(simulacao["penalidade"]),
                dinheiro(simulacao["taxa"]), dinheiro(simulacao["valor_liquido"])]])
    ui.paragrafo(f"Fórmula {simulacao['penalidade_detalhe']['clausula']}: "
                 f"{simulacao['penalidade_detalhe']['formula']}")

    cart.escolher_saida(p("P-MAR"), marina.id, "RESGATE")
    conferir_tudo(caso.id)
    _esperado("beneficiário tentando executar a própria transferência", cart.executar, p("P-MAR"), marina.id)
    execucao = cart.executar(p("P-DIE"), marina.id)
    ui.ok(f"execução {execucao.id}: líquido {dinheiro(execucao.valor_liquido)} → {execucao.destino}")
    repetida = cart.executar(p("P-DIE"), marina.id, execucao.chave_idempotencia)
    ui.ok(f"idempotência: mesma execução {repetida.id} (total de execuções={len(repo.execucoes)})")

    cart.escolher_saida(p("P-VER"), teo.id, "PORTABILIDADE")
    conferir_tudo(caso.id)
    execucao_teo = cart.executar(p("P-DIE"), teo.id)
    destino = repo.conta(execucao_teo.conta_destino_id)
    ui.ok(f"portabilidade de Téo: conta {destino.id} em {destino.estado} (titular {destino.titular_id})")
    ui.paragrafo("Restrição: " + destino.restricao)

    # ---------------------------------------------------------------- ATO 2
    ui.titulo("Ato 2 — país desconhecido, contestação, prova de vida (titular internada)")
    _esperado("abrir caso com jurisdição CER ainda não catalogada",
              cart.comunicar_evento, p("P-BRU"), CONTA_BOR, "2026-11-01", "ASSESSOR",
              "Comunicação precipitada do evento")
    caminho_cer = os.path.join(app.diretorio, "regras_exemplo", "CER.json")
    regra_cer = cart.importar_jurisdicao(p("P-ADM"), caminho_cer)
    ui.ok(f"país novo importado sem alterar código: {regra_cer['codigo']}@{regra_cer['versao']}")

    caso2 = cart.comunicar_evento(p("P-BRU"), CONTA_BOR, "2026-11-01", "ASSESSOR",
                                 "Evento comunicado pelo assessor da família")
    pleitos2 = {pl.beneficiario_id: pl for pl in repo.pleitos_do_caso(caso2.id)}
    kenji = pleitos2["P-KEN"]
    cart.contestar(p("P-PAU"), kenji.id, "Paulo (indicação revogada na v2) contesta a divisão", False)
    ui.ok(f"pleito de Kenji: {kenji.estado} (contestação aberta suspende)")
    _esperado("executar pleito contestado", cart.executar, p("P-DIE"), kenji.id)
    resultado = cart.prova_de_vida(p("P-HAN"), CONTA_BOR, "Hana está viva e internada; evento por engano")
    ui.ok(f"prova de vida: caso cancelado → {resultado}")

    # ---------------------------------------------------------------- ATO 3
    ui.titulo("Ato 3 — CER exige 3 confirmações; resgate vedado; residual vai para humano")
    caso3 = cart.comunicar_evento(p("P-BRU"), CONTA_BOR, "2026-11-30", "ASSESSOR",
                                 "Evento definitivo comunicado após o falecimento real (fictício)")
    pleitos3 = {pl.beneficiario_id: pl for pl in repo.pleitos_do_caso(caso3.id)}
    lia = pleitos3["P-LIA"]
    ui.tabela(["Campo", "Valor"], resumo(cart.regra_do_pleito(p("P-SOF"), lia.id)))

    cart.anexar_documento(p("P-LIA"), lia.id, "COMPROVACAO_VINCULO", {"vinculo": "sobrinha"})
    cart.anexar_documento(p("P-LIA"), lia.id, "PROVA_IDENTIDADE", {"forcar_score": "0.97"})
    cart.anexar_documento(p("P-LIA"), lia.id, "AUTORIZACAO_LOCAL", {"representante": "Representante Boreal"})
    for testemunha in ("P-MRT", "P-SER"):
        cart.confirmar_vinculo(p(testemunha), lia.id)
    conferir_tudo(caso3.id)
    cart.gerar_parecer(p("P-SOF"), lia.id)
    ui.aviso(f"com 2 confirmações: {lia.parecer.resultado} → {lia.parecer.justificativa}")
    cart.confirmar_vinculo(p("P-BIA"), lia.id)
    conferir_tudo(caso3.id)
    cart.avancar_tempo(horas=73)
    cart.gerar_parecer(p("P-SOF"), lia.id)
    ui.aviso(f"com 3 confirmações: {lia.parecer.resultado} (CER exige revisão humana)")
    cart.revisar_parecer(p("P-SOF"), lia.id, "APROVADO", "Revisão fictícia aprovada")
    _esperado("resgate vedado pela jurisdição CER", cart.escolher_saida, p("P-LIA"), lia.id, "RESGATE")
    cart.escolher_saida(p("P-LIA"), lia.id, "PORTABILIDADE")
    conferir_tudo(caso3.id)
    execucao_lia = cart.executar(p("P-DIE"), lia.id)
    ui.ok(f"Lia portou {execucao_lia.quantidade} unidades → conta {execucao_lia.conta_destino_id}")
    ui.aviso(f"residual da conta {CONTA_BOR}: {repo.conta(CONTA_BOR).quantidade} unidades "
             "(pleito de Kenji não concluído → destino depende de processo humano)")

    # ---------------------------------------------------------------- ATO 4
    ui.titulo("Ato 4 — auditoria: trilha encadeada, integridade e exportação")
    verificacao = cart.verificar_trilha(p("P-HEL"))
    ui.ok(f"integridade da trilha: {verificacao}")
    registros = cart.ler_trilha(p("P-HEL"), {"limite": 12})
    ui.tabela(["Seq", "Ação", "Ator", "De → Para", "Regra"],
              [[r["seq"], r["acao"], r["ator_id"], f"{r['estado_anterior']} → {r['estado_novo']}",
                r["versao_regra"]] for r in registros])
    _esperado("titular lendo a trilha completa", cart.ler_trilha, p("P-HAN"), {"limite": 5})
    caminho = cart.exportar_auditoria(p("P-HEL"), os.path.join(app.diretorio, "exportacoes", "trilha.jsonl"), True)
    ui.ok(f"trilha redigida exportada: {caminho}")
    caminho = cart.exportar_relatorio_caso(p("P-HEL"), caso.id,
                                          os.path.join(app.diretorio, "exportacoes", f"caso-{caso.id}.md"))
    ui.ok(f"relatório do caso: {caminho}")
    app.salvar()
    ui.titulo("Fim da demo — nada foi transferido fora das regras fictícias")