"""Validação/normalização do JSON de jurisdição (permite país novo sem código)."""
from __future__ import annotations

import copy

from src.nucleo.erros import ErroConfiguracao
from src.nucleo.modelos import TIPOS_DOCUMENTO
from src.nucleo.utilitarios import dec

PADROES = {
    "documentos_obrigatorios": [
        "ATESTADO_OBITO_FICTICIO", "COMPROVACAO_VINCULO", "PROVA_IDENTIDADE",
    ],
    "confirmacoes_independentes": 2,
    "prazo_contestacao_horas": 48,
    "exige_revisao_humana": False,
    "permite_portabilidade": True,
    "permite_resgate": True,
    "bloqueia_recebimento_direto": False,
    "exige_representante_local": False,
    "destino_bloqueio": "CUSTODIA_LOCAL_REPRESENTANTE",
    "idade_maioridade": 18,
    "limiar_biometria": "0.82",
    "taxa_mercado_percentual": "0.5",
    "taxa_portabilidade_percentual": "0.2",
    "penalidade_adicional_percentual": "0",
    "politica_conflito": "MAIS_RESTRITIVA",
    "penalidade": {"modo": "ISENTA"},
    "clausulas": [],
    "observacao": "Hipótese de laboratório. Não descreve a lei de nenhum país real.",
}
OBRIGATORIOS = ("codigo", "nome", "versao")
POLITICAS = ("MAIS_RESTRITIVA", "PREVALECE_ESTRUTURA", "PREVALECE_BENEFICIARIO")
MODOS_PENALIDADE = ("ISENTA", "FIXA", "ESCADA", "FORMULA")
CAMPOS_DECIMAIS = (
    "limiar_biometria", "taxa_mercado_percentual",
    "taxa_portabilidade_percentual", "penalidade_adicional_percentual",
)


def validar(dados: dict) -> dict:
    if not isinstance(dados, dict):
        raise ErroConfiguracao("Jurisdição deve ser um objeto JSON")
    regra = copy.deepcopy(PADROES)
    regra.update(copy.deepcopy(dados))

    for campo in OBRIGATORIOS:
        if not str(regra.get(campo, "")).strip():
            raise ErroConfiguracao(f"Campo obrigatório ausente: {campo}")

    codigo = str(regra["codigo"]).upper()
    if len(codigo) != 3 or not codigo.isalpha():
        raise ErroConfiguracao("codigo deve ter 3 letras (ex.: AUR, BOR, CER)")
    regra["codigo"] = codigo

    docs = regra["documentos_obrigatorios"]
    if not isinstance(docs, list) or any(d not in TIPOS_DOCUMENTO for d in docs):
        raise ErroConfiguracao(f"documentos_obrigatorios inválido. Válidos: {TIPOS_DOCUMENTO}")

    for campo in ("confirmacoes_independentes", "prazo_contestacao_horas", "idade_maioridade"):
        try:
            regra[campo] = int(regra[campo])
        except (TypeError, ValueError) as erro:
            raise ErroConfiguracao(f"{campo} deve ser inteiro") from erro
    if not 1 <= regra["confirmacoes_independentes"] <= 5:
        raise ErroConfiguracao("confirmacoes_independentes deve estar entre 1 e 5")
    if regra["prazo_contestacao_horas"] < 0:
        raise ErroConfiguracao("prazo_contestacao_horas não pode ser negativo")

    for campo in ("exige_revisao_humana", "permite_portabilidade", "permite_resgate",
                  "bloqueia_recebimento_direto", "exige_representante_local"):
        regra[campo] = bool(regra[campo])
    if not (regra["permite_portabilidade"] or regra["permite_resgate"]):
        raise ErroConfiguracao("Jurisdição precisa permitir ao menos uma saída")
    if regra["politica_conflito"] not in POLITICAS:
        raise ErroConfiguracao(f"politica_conflito deve ser um de {POLITICAS}")

    for campo in CAMPOS_DECIMAIS:
        regra[campo] = dec(regra[campo])
    if not 0 <= regra["limiar_biometria"] <= 1:
        raise ErroConfiguracao("limiar_biometria deve estar entre 0 e 1")

    clausulas = regra["clausulas"]
    if not isinstance(clausulas, list):
        raise ErroConfiguracao("clausulas deve ser lista de {id, campo, texto}")
    for clausula in clausulas:
        if not isinstance(clausula, dict) or not clausula.get("id") or not clausula.get("texto"):
            raise ErroConfiguracao("Cada cláusula precisa de id e texto")

    penalidade = regra["penalidade"]
    if not isinstance(penalidade, dict) or penalidade.get("modo") not in MODOS_PENALIDADE:
        raise ErroConfiguracao(f"penalidade.modo deve ser um de {MODOS_PENALIDADE}")
    modo = penalidade["modo"]
    if modo == "FIXA":
        penalidade["percentual"] = str(dec(penalidade.get("percentual", "0")))
    elif modo == "ESCADA":
        faixas = penalidade.get("faixas")
        if not isinstance(faixas, list) or not faixas:
            raise ErroConfiguracao("penalidade.faixas deve ser lista não vazia")
        for faixa in faixas:
            faixa["dias_min"] = int(faixa.get("dias_min", 0))
            faixa["percentual"] = str(dec(faixa.get("percentual", "0")))
        penalidade["faixas"] = sorted(faixas, key=lambda f: -f["dias_min"])
        penalidade["percentual_padrao"] = str(dec(penalidade.get("percentual_padrao", "0")))
    elif modo == "FORMULA":
        from src.regras.penalidade import AvaliadorFormula  # import local: evita ciclo

        if not penalidade.get("expressao"):
            raise ErroConfiguracao("penalidade.expressao é obrigatória no modo FORMULA")
        AvaliadorFormula(penalidade["expressao"])  # valida sintaxe/whitelist
    return regra