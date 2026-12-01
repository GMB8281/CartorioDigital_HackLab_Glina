"""Guarda: verificação de permissão em TODA operação + escopo + segregação."""
from __future__ import annotations

from src.nucleo.erros import ErroAutorizacao
from src.nucleo.modelos import Conta, Pessoa, Pleito
from src.seguranca.papeis import Papel, papeis_da_operacao


class Guarda:
    def __init__(self, repo):
        self.repo = repo

    def exigir_papel(self, ator: Pessoa, operacao: str) -> None:
        permitidos = papeis_da_operacao(operacao)
        if not permitidos:
            raise ErroAutorizacao(f"Operação desconhecida: {operacao}")
        if not set(ator.papeis) & set(permitidos):
            raise ErroAutorizacao(
                f"{ator.id} ({'/'.join(ator.papeis)}) não pode '{operacao}'. "
                f"Papéis permitidos: {', '.join(permitidos)}"
            )

    def exigir_titular(self, ator: Pessoa, conta: Conta) -> None:
        if ator.id != conta.titular_id:
            raise ErroAutorizacao(f"{ator.id} não é titular da conta {conta.id}")

    def exigir_escopo_pleito(self, ator: Pessoa, pleito: Pleito) -> None:
        if ator.id in (pleito.beneficiario_id, pleito.guardiao_id):
            return
        if set(ator.papeis) & {Papel.ASSESSOR, Papel.TESTEMUNHA, Papel.GUARDIAO}:
            return
        raise ErroAutorizacao(f"{ator.id} não tem escopo sobre o pleito {pleito.id}")

    def exigir_testemunha_independente(self, ator: Pessoa, conta: Conta, pleito: Pleito) -> None:
        if Papel.TESTEMUNHA not in ator.papeis:
            raise ErroAutorizacao("Apenas pessoa de confiança (TESTEMUNHA) confirma vínculo")
        if ator.id not in conta.testemunhas:
            raise ErroAutorizacao(f"{ator.id} não está no pool de confiança da conta {conta.id}")
        if ator.id in (pleito.beneficiario_id, pleito.guardiao_id):
            raise ErroAutorizacao("Beneficiário/guardião não confirma o próprio vínculo")
        versao = self.repo.versao_ativa(conta)
        indicados = {i.pessoa_id for i in versao.beneficiarios if i.status == "ATIVA"} if versao else set()
        if ator.id in indicados:
            raise ErroAutorizacao("Beneficiário da mesma conta não é testemunha independente")

    def exigir_segregacao_revisao(self, ator: Pessoa, pleito: Pleito) -> None:
        if ator.id in {c.testemunha_id for c in pleito.confirmacoes}:
            raise ErroAutorizacao("Segregação de funções: quem confirmou não revisa o parecer")
        if ator.id in (pleito.beneficiario_id, pleito.guardiao_id):
            raise ErroAutorizacao("Segregação de funções: parte interessada não revisa")

    def exigir_segregacao_execucao(self, ator: Pessoa, pleito: Pleito) -> None:
        if ator.id in {c.testemunha_id for c in pleito.confirmacoes}:
            raise ErroAutorizacao("Segregação de funções: quem confirmou não executa")
        if ator.id in (pleito.beneficiario_id, pleito.guardiao_id):
            raise ErroAutorizacao("Segregação de funções: beneficiário não executa")
        revisao = pleito.parecer.revisao if pleito.parecer else None
        if revisao and revisao.get("analista_id") == ator.id:
            raise ErroAutorizacao("Segregação de funções: quem revisou não executa")

    def exigir_dono_saida(self, ator: Pessoa, pleito: Pleito) -> None:
        if pleito.menor:
            if ator.id != pleito.guardiao_id:
                raise ErroAutorizacao("Beneficiário menor: apenas o guardião escolhe a saída")
            return
        if ator.id != pleito.beneficiario_id:
            raise ErroAutorizacao("Somente o próprio beneficiário escolhe a saída")