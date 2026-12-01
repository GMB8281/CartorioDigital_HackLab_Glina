"""Exportações em Markdown/JSONL (parecer, caso e trilha redigida)."""
from __future__ import annotations

import json
import os

from src.arquivos.persistencia import codificar
from src.nucleo.utilitarios import dinheiro, percentual


def salvar_texto(caminho: str, texto: str) -> str:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(texto)
    return caminho


def parecer_markdown(repo, pleito) -> str:
    parecer = pleito.parecer
    if not parecer:
        return f"# Pleito {pleito.id}\n\nSem parecer gerado.\n"
    linhas = [
        f"# Parecer {pleito.id} — v{parecer.versao}",
        "",
        f"- **Resultado:** {parecer.resultado}",
        f"- **Estado do pleito:** {pleito.estado}",
        f"- **Destino:** {parecer.destino}",
        f"- **Saídas permitidas:** {', '.join(parecer.saidas_permitidas)}",
        f"- **Versões de regra:** {parecer.versoes_regra}",
        f"- **Justificativa:** {parecer.justificativa}",
        "",
        "| Item | Descrição | Cumprido | Origem | Detalhe |",
        "|---|---|---|---|---|",
    ]
    for item in parecer.itens:
        linhas.append(
            f"| {item.codigo} | {item.descricao} | {'sim' if item.cumprido else 'NÃO'} "
            f"| {item.origem} | {item.detalhe} |"
        )
    if parecer.revisao:
        linhas += ["", f"**Revisão humana:** {parecer.revisao}"]
    linhas += ["", "> Regras fictícias de laboratório. Não é conclusão jurídica sobre país real."]
    return "\n".join(linhas) + "\n"


def caso_markdown(repo, caso_id: str) -> str:
    caso = repo.caso(caso_id)
    conta = repo.conta(caso.conta_id)
    linhas = [
        f"# Caso {caso.id} — conta {conta.id}",
        "",
        f"- Estado: **{caso.estado}** | aberto em {caso.aberto_em} | canal {caso.canal}",
        f"- Regra fixada: {caso.versoes_regra} | instruções v{caso.versao_instrucao}",
        "",
        "| Pleito | Beneficiário | % | Jurisdição | Estado | Parecer | Execução |",
        "|---|---|---|---|---|---|---|",
    ]
    for pleito in repo.pleitos_do_caso(caso.id):
        parecer = pleito.parecer.resultado if pleito.parecer else "-"
        linhas.append(
            f"| {pleito.id} | {pleito.beneficiario_id} | {percentual(pleito.percentual)} "
            f"| {pleito.jurisdicao} | {pleito.estado} | {parecer} | {pleito.execucao_id or '-'} |"
        )
    for execucao in [e for e in repo.execucoes if e.pleito_id in caso.pleitos]:
        linhas += [
            "",
            f"## Execução {execucao.id} ({execucao.tipo})",
            f"- Quantidade: {execucao.quantidade} | destino: {execucao.destino}",
            f"- Bruto: {dinheiro(execucao.valor_bruto)} | penalidade: {dinheiro(execucao.penalidade)}"
            f" | taxa: {dinheiro(execucao.taxa)} | **líquido: {dinheiro(execucao.valor_liquido)}**",
            f"- Memória: {execucao.detalhes.get('penalidade', {})}",
        ]
    return "\n".join(linhas) + "\n"


def trilha_jsonl(trilha, caminho: str, redigida: bool = True) -> str:
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        for registro in trilha.registros:
            dado = trilha.redigido(registro) if redigida else codificar(registro)
            arquivo.write(json.dumps(dado, ensure_ascii=False, default=str) + "\n")
    return caminho