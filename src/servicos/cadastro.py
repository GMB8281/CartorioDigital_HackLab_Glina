"""Cadastro de beneficiários, versões, revogação, guardiões e prova de vida."""
from __future__ import annotations

from src.nucleo.erros import ErroRegraNegocio
from src.nucleo.estados import EstadoConta, TERMINAIS_CASO, TERMINAIS_PLEITO
from src.nucleo.modelos import Indicacao, VersaoInstrucao
from src.nucleo.utilitarios import CEM, ZERO, dec, hash_estrutura, novo_id, q2
from src.seguranca.papeis import Papel


class ServicoCadastro:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------- helpers ----------
    def _normalizar(self, beneficiarios: list[dict]) -> list[Indicacao]:
        if not beneficiarios:
            raise ErroRegraNegocio("Informe ao menos um beneficiário")
        vistos, indicacoes = set(), []
        for item in beneficiarios:
            pessoa_id = item.get("pessoa_id")
            pessoa = self.ctx.repo.pessoa(pessoa_id)
            if pessoa_id in vistos:
                raise ErroRegraNegocio(f"Beneficiário duplicado: {pessoa_id}")
            vistos.add(pessoa_id)
            percentual = q2(item.get("percentual", ZERO))
            if percentual <= ZERO:
                raise ErroRegraNegocio(f"Percentual de {pessoa_id} deve ser maior que zero")
            indicacoes.append(Indicacao(pessoa.id, percentual, item.get("parentesco", ""),
                                        item.get("observacao", ""), "ATIVA"))
        total = sum((i.percentual for i in indicacoes), ZERO)
        if total != CEM:
            raise ErroRegraNegocio(f"Percentuais somam {q2(total)}% — precisam somar exatamente 100%")
        return indicacoes

    def _nova_versao(self, conta, ator, indicacoes, motivo, extras=None):
        anterior = self.ctx.repo.versao_ativa(conta)
        if anterior:
            anterior.ativa = False
        lista = list(indicacoes) + list(extras or [])
        versao = VersaoInstrucao(
            numero=(anterior.numero + 1) if anterior else 1,
            criada_em=self.ctx.agora(), criada_por=ator.id, motivo=motivo, beneficiarios=lista,
            revoga_versao=anterior.numero if anterior else None,
            hash_conteudo=hash_estrutura([[i.pessoa_id, str(i.percentual), i.status] for i in lista]),
            ativa=True,
        )
        conta.versoes.append(versao)
        self.ctx.auditar("INSTRUCOES_VERSIONADAS", ator, conta_id=conta.id,
                         versao_regra=f"INSTR-V{versao.numero}",
                         detalhes={"versao": versao.numero, "revoga_versao": versao.revoga_versao,
                                   "beneficiarios": [i.pessoa_id for i in lista if i.status == "ATIVA"],
                                   "hash": versao.hash_conteudo[:16], "motivo": motivo})
        return versao

    def _exigir_editavel(self, conta):
        if conta.estado != EstadoConta.ATIVA:
            raise ErroRegraNegocio(
                f"Conta {conta.id} está em {conta.estado}: alteração de beneficiários bloqueada "
                "após o início da análise sucessória (use prova de vida ou via humana)."
            )

    # ---------- operações ----------
    def indicar(self, ator, conta_id, beneficiarios, motivo):
        self.ctx.guarda.exigir_papel(ator, "conta.indicar")
        conta = self.ctx.repo.conta(conta_id)
        self.ctx.guarda.exigir_titular(ator, conta)
        self._exigir_editavel(conta)
        indicacoes = self._normalizar(beneficiarios)
        if any(i.pessoa_id == conta.titular_id for i in indicacoes):
            raise ErroRegraNegocio("O titular não pode ser o próprio beneficiário")
        return self._nova_versao(conta, ator, indicacoes, motivo or "Alteração de beneficiários")

    def revogar_indicacao(self, ator, conta_id, pessoa_id, motivo, redistribuicao):
        self.ctx.guarda.exigir_papel(ator, "conta.revogar_indicacao")
        conta = self.ctx.repo.conta(conta_id)
        self.ctx.guarda.exigir_titular(ator, conta)
        self._exigir_editavel(conta)
        versao = self.ctx.repo.versao_ativa(conta)
        if not versao or pessoa_id not in {i.pessoa_id for i in versao.beneficiarios if i.status == "ATIVA"}:
            raise ErroRegraNegocio(f"{pessoa_id} não possui indicação ativa para revogar")
        indicacoes = self._normalizar(redistribuicao)
        if any(i.pessoa_id == pessoa_id for i in indicacoes):
            raise ErroRegraNegocio("Beneficiário revogado não pode receber percentual na redistribuição")
        revogada = Indicacao(pessoa_id, ZERO, "", motivo or "Revogação pelo titular", "REVOGADA")
        return self._nova_versao(conta, ator, indicacoes,
                                 f"REVOGAÇÃO de {pessoa_id}: {motivo}", extras=[revogada])

    def historico(self, ator, conta_id):
        self.ctx.guarda.exigir_papel(ator, "conta.historico")
        conta = self.ctx.repo.conta(conta_id)
        self.ctx.auditar("HISTORICO_CONSULTADO", ator, conta_id=conta.id,
                         detalhes={"versoes": len(conta.versoes)})
        return conta.versoes

    def definir_testemunhas(self, ator, conta_id, ids):
        self.ctx.guarda.exigir_papel(ator, "conta.definir_testemunhas")
        conta = self.ctx.repo.conta(conta_id)
        self.ctx.guarda.exigir_titular(ator, conta)
        if len(ids) != 3 or len(set(ids)) != 3:
            raise ErroRegraNegocio("O pool de confiança precisa de exatamente 3 pessoas distintas (2 de 3)")
        versao = self.ctx.repo.versao_ativa(conta)
        indicados = {i.pessoa_id for i in versao.beneficiarios if i.status == "ATIVA"} if versao else set()
        for id_ in ids:
            pessoa = self.ctx.repo.pessoa(id_)
            if Papel.TESTEMUNHA not in pessoa.papeis:
                raise ErroRegraNegocio(f"{id_} não tem papel TESTEMUNHA")
            if id_ in indicados or id_ == conta.titular_id:
                raise ErroRegraNegocio(f"{id_} não é independente (titular/beneficiário)")
        conta.testemunhas = list(ids)
        self.ctx.auditar("POOL_CONFIANCA_DEFINIDO", ator, conta_id=conta.id,
                         detalhes={"testemunhas": list(ids)})
        return conta.testemunhas

    def substituir_guardiao(self, ator, conta_id, antigo_id, novo_id_, motivo):
        self.ctx.guarda.exigir_papel(ator, "conta.substituir_guardiao")
        conta = self.ctx.repo.conta(conta_id)
        if Papel.TITULAR in ator.papeis:
            self.ctx.guarda.exigir_titular(ator, conta)
        novo = self.ctx.repo.pessoa(novo_id_)
        if Papel.GUARDIAO not in novo.papeis:
            raise ErroRegraNegocio(f"{novo_id_} não tem papel GUARDIAO")
        if antigo_id in conta.guardianes:
            conta.guardianes[conta.guardianes.index(antigo_id)] = novo_id_
        elif novo_id_ not in conta.guardianes:
            conta.guardianes.append(novo_id_)
        afetados = []
        for pleito in self.ctx.repo.pleitos:
            if pleito.conta_id == conta.id and pleito.guardiao_id == antigo_id and pleito.estado not in TERMINAIS_PLEITO:
                documento = self.ctx.cofre.emitir(
                    "TERMO_GUARDIAO", ator.id, caso_id=pleito.caso_id, pleito_id=pleito.id,
                    campos={"guardiao": novo_id_, "beneficiario": pleito.beneficiario_id,
                            "idade": self.ctx.repo.pessoa(pleito.beneficiario_id).idade},
                )
                pleito.guardiao_id = novo_id_
                pleito.documentos.append(documento.id)
                afetados.append(pleito.id)
                self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
        self.ctx.auditar("GUARDIAO_SUBSTITUIDO", ator, conta_id=conta.id,
                         detalhes={"antigo": antigo_id, "novo": novo_id_, "motivo": motivo,
                                   "pleitos_afetados": afetados})
        return conta.guardianes

    def prova_de_vida(self, ator, conta_id, observacao):
        self.ctx.guarda.exigir_papel(ator, "conta.prova_de_vida")
        conta = self.ctx.repo.conta(conta_id)
        self.ctx.guarda.exigir_titular(ator, conta)
        documento = self.ctx.cofre.emitir(
            "PROVA_DE_VIDA", ator.id,
            campos={"titular": conta.titular_id, "conta": conta.id, "observacao": observacao},
        )
        executados, cancelados = [], []
        for caso in self.ctx.repo.casos_da_conta(conta.id):
            if caso.estado in TERMINAIS_CASO:
                continue
            for pleito in self.ctx.repo.pleitos_do_caso(caso.id):
                if pleito.estado == "EXECUTADO":
                    executados.append(pleito.id)
                elif pleito.estado not in TERMINAIS_PLEITO:
                    self.ctx.transicionar_pleito(pleito, "CANCELADO", ator, "PLEITO_CANCELADO_PROVA_DE_VIDA",
                                                 {"documento_id": documento.id})
                    cancelados.append(pleito.id)
            caso.motivo_encerramento = observacao
            caso.encerrado_em = self.ctx.agora()
            self.ctx.transicionar_caso(caso, "CANCELADO", ator, "CASO_CANCELADO_PROVA_DE_VIDA",
                                       {"documento_id": documento.id})
        if conta.estado != EstadoConta.ATIVA:
            self.ctx.transicionar_conta(conta, EstadoConta.ATIVA, ator, "CONTA_REATIVADA_PROVA_DE_VIDA",
                                        {"documento_id": documento.id})
        if executados:
            self.ctx.auditar("REVERSAO_MANUAL_NECESSARIA", ator, conta_id=conta.id,
                             detalhes={"pleitos_ja_executados": executados,
                                       "aviso": "transferência irreversível exige processo humano"})
        return {"cancelados": cancelados, "ja_executados": executados, "documento_id": documento.id}