"""Papéis e matriz de permissões (fonte única da verdade)."""
from __future__ import annotations


class Papel:
    TITULAR = "TITULAR"
    BENEFICIARIO = "BENEFICIARIO"
    ASSESSOR = "ASSESSOR"
    TESTEMUNHA = "TESTEMUNHA"
    CONFERENTE = "CONFERENTE"
    ANALISTA = "ANALISTA"
    GUARDIAO = "GUARDIAO"
    OPERADOR = "OPERADOR"
    AUDITOR = "AUDITOR"
    ADMINISTRADOR = "ADMINISTRADOR"
    SISTEMA = "SISTEMA"


# (operação, papéis permitidos, descrição) — vira teste de acesso permitido/negado.
MATRIZ_PERMISSOES = [
    ("conta.indicar", (Papel.TITULAR,), "Cadastrar/alterar beneficiários e percentuais"),
    ("conta.revogar_indicacao", (Papel.TITULAR,), "Revogar indicação anterior"),
    ("conta.historico", (Papel.TITULAR, Papel.ANALISTA, Papel.AUDITOR), "Ver histórico de instruções"),
    ("conta.prova_de_vida", (Papel.TITULAR,), "Revogar o evento (titular vivo)"),
    ("conta.substituir_guardiao", (Papel.TITULAR, Papel.ANALISTA), "Substituir guardião"),
    ("conta.definir_testemunhas", (Papel.TITULAR,), "Definir pool de pessoas de confiança"),
    ("caso.comunicar_evento", (Papel.ASSESSOR, Papel.BENEFICIARIO, Papel.TESTEMUNHA), "Comunicar evento sucessório"),
    ("caso.localizar", (Papel.ASSESSOR, Papel.OPERADOR), "Localizar beneficiário que não sabia"),
    ("caso.consultar", (Papel.TITULAR, Papel.BENEFICIARIO, Papel.ASSESSOR, Papel.ANALISTA,
                        Papel.OPERADOR, Papel.AUDITOR, Papel.TESTEMUNHA, Papel.GUARDIAO,
                        Papel.CONFERENTE, Papel.ADMINISTRADOR), "Consultar contas/casos/pleitos"),
    ("pleito.anexar_documento", (Papel.BENEFICIARIO, Papel.GUARDIAO, Papel.ASSESSOR, Papel.TESTEMUNHA), "Anexar documento fictício"),
    ("documento.conferir", (Papel.CONFERENTE, Papel.ANALISTA), "Conferir autenticidade do documento"),
    ("documento.ler", (Papel.CONFERENTE, Papel.ANALISTA, Papel.AUDITOR), "Ler conteúdo no cofre"),
    ("pleito.confirmar_vinculo", (Papel.TESTEMUNHA,), "Confirmar vínculo (2 de 3)"),
    ("pleito.contestar", (Papel.BENEFICIARIO, Papel.GUARDIAO, Papel.TESTEMUNHA), "Registrar contestação"),
    ("contestacao.resolver", (Papel.ANALISTA,), "Registrar decisão humana sobre contestação"),
    ("pleito.designar_guardiao", (Papel.ANALISTA, Papel.GUARDIAO), "Designar/aceitar guardião"),
    ("parecer.gerar", (Papel.ANALISTA, Papel.OPERADOR, Papel.ASSESSOR), "Gerar parecer da máquina de jurisdições"),
    ("parecer.revisar", (Papel.ANALISTA,), "Revisão humana do parecer"),
    ("parecer.escalar", (Papel.ANALISTA,), "Escalar para avaliação jurídica humana"),
    ("pleito.simular", (Papel.BENEFICIARIO, Papel.GUARDIAO, Papel.ANALISTA, Papel.ASSESSOR, Papel.OPERADOR), "Simular portabilidade/resgate"),
    ("pleito.escolher_saida", (Papel.BENEFICIARIO, Papel.GUARDIAO), "Escolher portabilidade ou resgate"),
    ("pleito.executar", (Papel.OPERADOR,), "Executar transferência/resgate"),
    ("regras.consultar", (Papel.TITULAR, Papel.BENEFICIARIO, Papel.ASSESSOR, Papel.ANALISTA,
                          Papel.OPERADOR, Papel.AUDITOR, Papel.ADMINISTRADOR, Papel.GUARDIAO,
                          Papel.TESTEMUNHA, Papel.CONFERENTE), "Consultar jurisdições"),
    ("regras.importar", (Papel.ADMINISTRADOR, Papel.ANALISTA), "Importar/criar jurisdição nova"),
    ("regras.repinar", (Papel.ANALISTA,), "Reavaliar pleito com versão de regra mais recente"),
    ("mercado.consultar", (Papel.BENEFICIARIO, Papel.ANALISTA, Papel.OPERADOR, Papel.ASSESSOR,
                           Papel.ADMINISTRADOR, Papel.GUARDIAO), "Consultar livro/cotação"),
    ("mercado.repor", (Papel.ADMINISTRADOR,), "Repor liquidez simulada"),
    ("auditoria.ler", (Papel.AUDITOR, Papel.ANALISTA), "Ler trilha (analista vê redigida)"),
    ("auditoria.exportar", (Papel.AUDITOR,), "Exportar trilha"),
    ("auditoria.verificar", (Papel.AUDITOR, Papel.ADMINISTRADOR), "Verificar integridade da trilha"),
    ("sistema.tempo", (Papel.ADMINISTRADOR,), "Avançar relógio simulado"),
]

PERMISSOES = {operacao: papeis for operacao, papeis, _ in MATRIZ_PERMISSOES}


def papeis_da_operacao(operacao: str) -> tuple[str, ...]:
    return PERMISSOES.get(operacao, ())


def linhas_matriz() -> list[list[str]]:
    return [[op, ", ".join(papeis), descricao] for op, papeis, descricao in MATRIZ_PERMISSOES]