"""Máquina de múltiplas jurisdições: consolidação + parecer explicável."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from src.nucleo.estados import EstadoPleito
from src.nucleo.utilitarios import CEM, de_iso, q2

RESULTADO_ESTADO = {
    "APROVADO": EstadoPleito.APROVADO,
    "NEGADO": EstadoPleito.NEGADO,
    "PENDENTE_DOCUMENTOS": EstadoPleito.PENDENTE_DOCUMENTOS,
    "PENDENTE_PRAZO": EstadoPleito.EM_CONTESTACAO,
    "PENDENTE_REVISAO": EstadoPleito.AGUARDANDO_REVISAO,
    "SUSPENSO": EstadoPleito.SUSPENSO,
}


def clausula_de(regra: dict, campo: str) -> str:
    for clausula in regra.get("clausulas", []):
        if clausula.get("campo") == campo:
            return clausula["id"]
    return f"{regra['codigo']}-GERAL"


def consolidar(estrutura: dict, beneficiario: dict) -> dict:
    """Regra efetiva = país da estrutura ⊕ país do beneficiário, com origem por campo.

    MAIS_RESTRITIVA:
      · max → confirmações, prazo, maioridade, limiar, taxas
      · ou  → revisão humana, bloqueio de recebimento, representante local
      · e   → saídas permitidas (só vale se AMBOS permitirem)
    """
    politica = estrutura["politica_conflito"]
    origens: dict[str, str] = {}

    def escolher(campo, valor_a, valor_b, criterio):
        if politica == "PREVALECE_ESTRUTURA":
            valor, fonte = valor_a, estrutura
        elif politica == "PREVALECE_BENEFICIARIO":
            valor, fonte = valor_b, beneficiario
        elif criterio == "max":
            valor = max(valor_a, valor_b)
            fonte = estrutura if valor_a >= valor_b else beneficiario
        elif criterio == "ou":
            valor = bool(valor_a) or bool(valor_b)
            fonte = estrutura if valor_a else beneficiario
        else:  # "e": ambos precisam permitir; a origem é quem restringe
            valor = bool(valor_a) and bool(valor_b)
            fonte = estrutura if not valor_a else beneficiario
        origens[campo] = clausula_de(fonte, campo)
        return valor

    documentos = sorted(
        set(estrutura["documentos_obrigatorios"]) | set(beneficiario["documentos_obrigatorios"])
    )
    origens["documentos_obrigatorios"] = " + ".join([
        clausula_de(estrutura, "documentos_obrigatorios"),
        clausula_de(beneficiario, "documentos_obrigatorios"),
    ])

    efetiva = {
        "estrutura": estrutura["codigo"],
        "beneficiario": beneficiario["codigo"],
        "politica_conflito": politica,
        "versoes": {"estrutura": estrutura["versao"], "beneficiario": beneficiario["versao"]},
        "documentos_obrigatorios": documentos,
        "confirmacoes_independentes": escolher(
            "confirmacoes_independentes", estrutura["confirmacoes_independentes"],
            beneficiario["confirmacoes_independentes"], "max"),
        "prazo_contestacao_horas": escolher(
            "prazo_contestacao_horas", estrutura["prazo_contestacao_horas"],
            beneficiario["prazo_contestacao_horas"], "max"),
        "exige_revisao_humana": escolher(
            "exige_revisao_humana", estrutura["exige_revisao_humana"],
            beneficiario["exige_revisao_humana"], "ou"),
        "permite_portabilidade": escolher(
            "permite_portabilidade", estrutura["permite_portabilidade"],
            beneficiario["permite_portabilidade"], "e"),
        "permite_resgate": escolher(
            "permite_resgate", estrutura["permite_resgate"],
            beneficiario["permite_resgate"], "e"),
        "bloqueia_recebimento_direto": escolher(
            "bloqueia_recebimento_direto", estrutura["bloqueia_recebimento_direto"],
            beneficiario["bloqueia_recebimento_direto"], "ou"),
        "exige_representante_local": escolher(
            "exige_representante_local", estrutura["exige_representante_local"],
            beneficiario["exige_representante_local"], "ou"),
        "idade_maioridade": escolher(
            "idade_maioridade", estrutura["idade_maioridade"],
            beneficiario["idade_maioridade"], "max"),
        "limiar_biometria": escolher(
            "limiar_biometria", estrutura["limiar_biometria"],
            beneficiario["limiar_biometria"], "max"),
        "taxa_mercado_percentual": escolher(
            "taxa_mercado_percentual", estrutura["taxa_mercado_percentual"],
            beneficiario["taxa_mercado_percentual"], "max"),
        "taxa_portabilidade_percentual": escolher(
            "taxa_portabilidade_percentual", estrutura["taxa_portabilidade_percentual"],
            beneficiario["taxa_portabilidade_percentual"], "max"),
        "penalidade": estrutura["penalidade"],
        "penalidade_adicional_percentual": beneficiario["penalidade_adicional_percentual"],
        "destino_bloqueio": beneficiario["destino_bloqueio"],
        "origens": origens,
    }
    efetiva["origens"]["penalidade"] = clausula_de(estrutura, "penalidade")
    efetiva["origens"]["penalidade_adicional_percentual"] = clausula_de(
        beneficiario, "penalidade_adicional_percentual")
    efetiva["destino"] = (
        efetiva["destino_bloqueio"] if efetiva["bloqueia_recebimento_direto"] else "DIRETO_BENEFICIARIO"
    )
    efetiva["saidas_permitidas"] = [
        saida for saida, ok in (
            ("PORTABILIDADE", efetiva["permite_portabilidade"]),
            ("RESGATE", efetiva["permite_resgate"]),
        ) if ok
    ]
    efetiva["clausulas"] = [
        dict(clausula, jurisdicao=regra["codigo"])
        for regra in (estrutura, beneficiario) for clausula in regra.get("clausulas", [])
    ]
    return efetiva


@dataclass
class Fatos:
    """Fatos observáveis do pleito (entrada pura do motor → fácil de testar)."""
    percentual_total: Decimal = CEM
    indicacao_vigente: bool = True
    evento_revogado: bool = False
    documentos_autenticos: set = field(default_factory=set)
    score_biometrico: Decimal | None = None
    confirmantes_distintos: list = field(default_factory=list)
    contestacoes_abertas: int = 0
    contestacoes_judiciais: int = 0
    contestacao_procedente: bool = False
    prazo_fim: str | None = None
    prazo_decorrido: bool = False
    revisao_aprovada: bool = False
    menor: bool = False
    guardiao_definido: bool = False
    termo_guardiao_autenticado: bool = False


def avaliar(fatos: Fatos, regra: dict):
    """Gera o parecer: cada item aponta a cláusula fictícia que o sustenta."""
    from src.nucleo.modelos import ItemParecer, Parecer  # import local: evita ciclo

    origens = regra["origens"]
    itens: list[ItemParecer] = []

    def add(codigo, descricao, cumprido, campo, detalhe="", bloqueante=True):
        itens.append(ItemParecer(codigo, descricao, bool(cumprido),
                                 origens.get(campo, "n/d"), bloqueante, detalhe))

    for tipo in regra["documentos_obrigatorios"]:
        add(f"DOC-{tipo}", f"Documento {tipo} emitido e conferido",
            tipo in fatos.documentos_autenticos, "documentos_obrigatorios")

    if "PROVA_IDENTIDADE" in regra["documentos_obrigatorios"]:
        limiar = regra["limiar_biometria"]
        ok = fatos.score_biometrico is not None and fatos.score_biometrico >= limiar
        add("ID-BIO", f"Prova de identidade simulada ≥ {limiar}", ok, "limiar_biometria",
            f"score={fatos.score_biometrico if fatos.score_biometrico is not None else 'ausente'}")

    exigidas = regra["confirmacoes_independentes"]
    recebidas = len(set(fatos.confirmantes_distintos))
    add("CONF-INDEP", f"{exigidas} confirmações de pessoas distintas do pool de confiança",
        recebidas >= exigidas, "confirmacoes_independentes",
        f"distintas={recebidas}; exigidas={exigidas}")

    add("PRAZO-CONT", f"Prazo de contestação de {regra['prazo_contestacao_horas']}h decorrido",
        fatos.prazo_decorrido, "prazo_contestacao_horas",
        f"fim={fatos.prazo_fim or 'não iniciado'}")
    add("CONT-ABERTA", "Nenhuma contestação aberta", fatos.contestacoes_abertas == 0,
        "prazo_contestacao_horas", f"abertas={fatos.contestacoes_abertas}")
    add("CONT-JUD", "Nenhuma contestação judicial", fatos.contestacoes_judiciais == 0,
        "prazo_contestacao_horas", f"judiciais={fatos.contestacoes_judiciais}")
    add("CONT-PROC", "Nenhuma contestação julgada procedente", not fatos.contestacao_procedente,
        "prazo_contestacao_horas")

    add("REV-HUM", "Revisão humana de analista registrada",
        fatos.revisao_aprovada if regra["exige_revisao_humana"] else True,
        "exige_revisao_humana",
        "obrigatória nesta jurisdição" if regra["exige_revisao_humana"] else "não exigida")

    add("MENOR-GUARD", "Menor de idade com guardião designado e termo conferido",
        (not fatos.menor) or (fatos.guardiao_definido and fatos.termo_guardiao_autenticado),
        "idade_maioridade", f"menor={fatos.menor}; guardião={fatos.guardiao_definido}")

    add("IND-VIG", "Indicação vigente na versão fixada do caso", fatos.indicacao_vigente,
        "documentos_obrigatorios")
    add("PCT-100", "Percentuais das indicações somam 100%", fatos.percentual_total == CEM,
        "documentos_obrigatorios", f"soma={q2(fatos.percentual_total)}%")
    add("EVENTO-VALIDO", "Evento não revogado (sem prova de vida do titular)",
        not fatos.evento_revogado, "documentos_obrigatorios")

    add("JUR-DEST", f"Destino do valor: {regra['destino']}", True,
        "bloqueia_recebimento_direto",
        "recebimento direto vedado — custódia/representante local"
        if regra["bloqueia_recebimento_direto"] else "recebimento direto permitido",
        bloqueante=False)

    pendentes = [item for item in itens if item.bloqueante and not item.cumprido]
    codigos = {item.codigo for item in pendentes}

    if codigos & {"IND-VIG", "PCT-100", "EVENTO-VALIDO", "CONT-PROC"}:
        resultado = "NEGADO"
    elif codigos & {"CONT-ABERTA", "CONT-JUD"}:
        resultado = "SUSPENSO"
    elif any(c.startswith("DOC-") for c in codigos) or codigos & {"ID-BIO", "CONF-INDEP", "MENOR-GUARD"}:
        resultado = "PENDENTE_DOCUMENTOS"
    elif "PRAZO-CONT" in codigos:
        resultado = "PENDENTE_PRAZO"
    elif "REV-HUM" in codigos:
        resultado = "PENDENTE_REVISAO"
    else:
        resultado = "APROVADO"

    if resultado == "APROVADO":
        justificativa = (
            "Todos os itens bloqueantes cumpridos. Regra efetiva "
            f"{regra['estrutura']}@{regra['versoes']['estrutura']} ⊕ "
            f"{regra['beneficiario']}@{regra['versoes']['beneficiario']} "
            f"({regra['politica_conflito']}). Destino: {regra['destino']}. "
            "Hipótese de laboratório — não é conclusão jurídica sobre país real."
        )
    else:
        primeiro = pendentes[0]
        justificativa = (
            f"{resultado}: impedido por {primeiro.origem} — {primeiro.descricao} "
            f"({primeiro.detalhe}). Itens pendentes: {', '.join(i.codigo for i in pendentes)}."
        )

    return Parecer(
        versao=1, instante="", resultado=resultado, justificativa=justificativa, itens=itens,
        regra=regra, versoes_regra=dict(regra["versoes"]), destino=regra["destino"],
        saidas_permitidas=list(regra["saidas_permitidas"]),
        estado_sugerido=RESULTADO_ESTADO[resultado],
    )


def prazo_decorrido(fatos: Fatos, agora: datetime) -> bool:
    if not fatos.prazo_fim:
        return False
    return agora >= de_iso(fatos.prazo_fim)


def resumo(regra: dict) -> list[list[str]]:
    return [
        ["Estrutura / beneficiário", f"{regra['estrutura']} / {regra['beneficiario']}"],
        ["Versões", f"{regra['versoes']['estrutura']} / {regra['versoes']['beneficiario']}"],
        ["Política de conflito", regra["politica_conflito"]],
        ["Documentos", ", ".join(regra["documentos_obrigatorios"])],
        ["Confirmações distintas", str(regra["confirmacoes_independentes"])],
        ["Prazo de contestação (h)", str(regra["prazo_contestacao_horas"])],
        ["Revisão humana", "sim" if regra["exige_revisao_humana"] else "não"],
        ["Recebimento direto", "vedado" if regra["bloqueia_recebimento_direto"] else "permitido"],
        ["Maioridade", str(regra["idade_maioridade"])],
        ["Saídas permitidas", ", ".join(regra["saidas_permitidas"])],
        ["Destino", regra["destino"]],
        ["Penalidade", regra["penalidade"].get("expressao", regra["penalidade"]["modo"])],
    ]