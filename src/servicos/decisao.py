"""Parecer da máquina de jurisdições, revisão humana e simulação de saída."""
from __future__ import annotations

from src.nucleo.erros import ErroRegraNegocio
from src.nucleo.estados import AVALIAVEIS_PLEITO, EstadoPleito, TERMINAIS_PLEITO
from src.nucleo.modelos import Conta
from src.nucleo.utilitarios import ZERO, de_iso
from src.regras.motor import Fatos, consolidar, avaliar
from src.nucleo.estados import EstadoCaso


class ServicoDecisao:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------- regra ----------
    def regra_efetiva(self, pleito) -> dict:
        conta = self.ctx.repo.conta(pleito.conta_id)
        estrutura = self.ctx.catalogo.obter(conta.jurisdicao, pleito.versoes_regra.get(conta.jurisdicao))
        beneficiario = self.ctx.catalogo.obter(pleito.jurisdicao, pleito.versoes_regra.get(pleito.jurisdicao))
        return consolidar(estrutura, beneficiario)

    def regra_do_pleito(self, ator, pleito_id) -> dict:
        self.ctx.guarda.exigir_papel(ator, "regras.consultar")
        return self.regra_efetiva(self.ctx.repo.pleito(pleito_id))

    # ---------- fatos ----------
    def fatos(self, pleito) -> Fatos:
        repo = self.ctx.repo
        conta = repo.conta(pleito.conta_id)
        caso = repo.caso(pleito.caso_id)
        versao = repo.versao_ativa(conta)
        vigente = bool(versao) and versao.numero == caso.versao_instrucao and any(
            i.pessoa_id == pleito.beneficiario_id and i.status == "ATIVA" for i in versao.beneficiarios
        )
        documentos = repo.documentos_do_pleito(pleito)
        autenticos = {d.tipo for d in documentos if d.autenticidade == "VERIFICADA"}
        scores = [d.score_biometrico for d in documentos
                  if d.tipo == "PROVA_IDENTIDADE" and d.autenticidade == "VERIFICADA"
                  and d.score_biometrico is not None]
        confirmantes = sorted({
            c.testemunha_id for c in pleito.confirmacoes
            if repo.documento(c.documento_id).autenticidade == "VERIFICADA"
        })
        revisao = pleito.parecer.revisao if pleito.parecer else None
        revisao_valida = bool(revisao) and revisao.get("versoes_regra") == pleito.versoes_regra
        prazo_fim = pleito.prazo_contestacao_fim
        return Fatos(
            percentual_total=repo.total_percentual(conta),
            indicacao_vigente=vigente,
            evento_revogado=(caso.estado == EstadoCaso.CANCELADO),
            documentos_autenticos=autenticos,
            score_biometrico=max(scores) if scores else None,
            confirmantes_distintos=confirmantes,
            contestacoes_abertas=sum(1 for c in pleito.contestacoes if c.estado == "ABERTA"),
            contestacoes_judiciais=sum(1 for c in pleito.contestacoes if c.estado == "JUDICIAL"),
            contestacao_procedente=any(c.estado == "PROCEDENTE" for c in pleito.contestacoes),
            prazo_fim=prazo_fim,
            prazo_decorrido=bool(prazo_fim) and self.ctx.relogio.agora() >= de_iso(prazo_fim),
            revisao_aprovada=revisao_valida and revisao.get("decisao") == "APROVADO",
            menor=pleito.menor,
            guardiao_definido=bool(pleito.guardiao_id),
            termo_guardiao_autenticado="TERMO_GUARDIAO" in autenticos,
        )

    # ---------- parecer ----------
    def _avaliar(self, pleito, ator):
        regra = self.regra_efetiva(pleito)
        parecer = avaliar(self.fatos(pleito), regra)
        anterior = pleito.parecer
        parecer.versao = (anterior.versao + 1) if anterior else 1
        parecer.instante = self.ctx.agora()
        if anterior and anterior.revisao and anterior.revisao.get("versoes_regra") == pleito.versoes_regra:
            parecer.revisao = anterior.revisao
        pleito.parecer = parecer
        if pleito.estado in AVALIAVEIS_PLEITO:
            sugerido = parecer.estado_sugerido
            if pleito.estado != sugerido and self.ctx.pode_pleito(pleito.estado, sugerido):
                self.ctx.transicionar_pleito(pleito, sugerido, ator, "PARECER_GERADO",
                                             {"resultado": parecer.resultado,
                                              "pendentes": parecer.pendentes(),
                                              "versao_parecer": parecer.versao})
            else:
                self.ctx.auditar("PARECER_ATUALIZADO", ator, conta_id=pleito.conta_id,
                                 caso_id=pleito.caso_id, pleito_id=pleito.id,
                                 estado_anterior=pleito.estado, estado_novo=pleito.estado,
                                 versao_regra=self.ctx.versao_regra(pleito),
                                 detalhes={"resultado": parecer.resultado,
                                           "pendentes": parecer.pendentes()})
        self._sincronizar_caso(pleito, ator)
        return parecer

    def _sincronizar_caso(self, pleito, ator):
        caso = self.ctx.repo.caso(pleito.caso_id)
        pleitos = self.ctx.repo.pleitos_do_caso(caso.id)
        if any(p.estado == EstadoPleito.SUSPENSO for p in pleitos):
            alvo = EstadoCaso.SUSPENSO
        elif all(p.estado in TERMINAIS_PLEITO for p in pleitos):
            alvo = EstadoCaso.CONCLUIDO
        elif any(p.estado == EstadoPleito.EXECUTADO for p in pleitos):
            alvo = EstadoCaso.PARCIALMENTE_EXECUTADO
        elif any(p.estado == EstadoPleito.APROVADO for p in pleitos):
            alvo = EstadoCaso.EM_DECISAO
        else:
            alvo = EstadoCaso.EM_ANALISE
        if caso.estado != alvo and self.ctx.pode_caso(caso.estado, alvo):
            self.ctx.transicionar_caso(caso, alvo, ator, "CASO_SINCRONIZADO",
                                       {"pleitos": len(pleitos)})

    def gerar_parecer(self, ator, pleito_id):
        self.ctx.guarda.exigir_papel(ator, "parecer.gerar")
        return self._avaliar(self.ctx.repo.pleito(pleito_id), ator)

    def reavaliar_interno(self, pleito_id):
        """Automação interna: só reavalia, nunca executa."""
        return self._avaliar(self.ctx.repo.pleito(pleito_id), self.ctx.sistema)

    def revisar(self, ator, pleito_id, decisao, texto):
        self.ctx.guarda.exigir_papel(ator, "parecer.revisar")
        pleito = self.ctx.repo.pleito(pleito_id)
        self.ctx.guarda.exigir_segregacao_revisao(ator, pleito)
        if decisao not in ("APROVADO", "NEGADO", "PEDIR_DOCUMENTOS"):
            raise ErroRegraNegocio("decisao deve ser APROVADO, NEGADO ou PEDIR_DOCUMENTOS")
        if not pleito.parecer:
            raise ErroRegraNegocio("Gere o parecer automático antes da revisão humana")
        if pleito.estado in TERMINAIS_PLEITO:
            raise ErroRegraNegocio(f"Pleito encerrado ({pleito.estado})")
        pleito.parecer.revisao = {
            "analista_id": ator.id, "decisao": decisao, "texto": texto,
            "instante": self.ctx.agora(), "versoes_regra": dict(pleito.versoes_regra),
        }
        self.ctx.auditar("REVISAO_HUMANA_REGISTRADA", ator, conta_id=pleito.conta_id,
                         caso_id=pleito.caso_id, pleito_id=pleito.id,
                         versao_regra=self.ctx.versao_regra(pleito),
                         detalhes={"decisao": decisao, "texto": texto})
        if decisao == "NEGADO":
            self.ctx.transicionar_pleito(pleito, EstadoPleito.NEGADO, ator, "PLEITO_NEGADO_REVISAO")
            self._sincronizar_caso(pleito, ator)
            return pleito.parecer
        if decisao == "PEDIR_DOCUMENTOS":
            self.ctx.transicionar_pleito(pleito, EstadoPleito.PENDENTE_DOCUMENTOS, ator,
                                         "REVISAO_PEDE_DOCUMENTOS", {"texto": texto})
            return pleito.parecer
        return self._avaliar(pleito, ator)

    def escalar(self, ator, pleito_id, motivo):
        self.ctx.guarda.exigir_papel(ator, "parecer.escalar")
        pleito = self.ctx.repo.pleito(pleito_id)
        if pleito.estado in TERMINAIS_PLEITO:
            raise ErroRegraNegocio("Pleito encerrado não pode ser escalado")
        self.ctx.transicionar_pleito(pleito, EstadoPleito.SUSPENSO, ator, "ESCALADO_JURIDICO_HUMANO",
                                     {"motivo": motivo})
        self._sincronizar_caso(pleito, ator)
        return pleito

    def simular_saida(self, ator, pleito_id, tipo):
        self.ctx.guarda.exigir_papel(ator, "pleito.simular")
        pleito = self.ctx.repo.pleito(pleito_id)
        return self.ctx.servicos["execucao"].calcular(pleito, tipo)