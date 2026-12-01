"""Evento sucessório, localização, documentos, conferência, confirmações e contestação."""
from __future__ import annotations

from datetime import timedelta

from src.nucleo.erros import ErroAutorizacao, ErroConfiguracao, ErroRegraNegocio
from src.nucleo.estados import EstadoCaso, EstadoConta, EstadoPleito, TERMINAIS_PLEITO
from src.nucleo.modelos import Caso, Confirmacao, Contestacao, Notificacao, Pleito
from src.nucleo.utilitarios import (
    CEM, dec, hash_estrutura, iso, novo_id, q2, score_biometrico_simulado,
)
from src.regras.motor import consolidar
from src.seguranca.papeis import Papel


class ServicoSucessao:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------- evento ----------
    def comunicar_evento(self, ator, conta_id, data_obito, canal, relato):
        self.ctx.guarda.exigir_papel(ator, "caso.comunicar_evento")
        repo = self.ctx.repo
        conta = repo.conta(conta_id)
        if conta.estado != EstadoConta.ATIVA:
            raise ErroRegraNegocio(f"Conta {conta.id} em {conta.estado}: evento já comunicado ou conta encerrada")
        if repo.caso_aberto(conta_id):
            raise ErroRegraNegocio("Já existe caso sucessório em aberto para esta conta")
        versao = repo.versao_ativa(conta)
        indicacoes = [i for i in versao.beneficiarios if i.status == "ATIVA"] if versao else []
        if not indicacoes:
            raise ErroRegraNegocio("Não há indicação ativa de beneficiários")
        if repo.total_percentual(conta) != CEM:
            raise ErroRegraNegocio("Percentuais das indicações não somam 100%")

        # valida jurisdições ANTES de escrever qualquer coisa (nada de estado parcial)
        codigos = {conta.jurisdicao} | {repo.pessoa(i.pessoa_id).jurisdicao for i in indicacoes}
        versoes = {}
        for codigo in sorted(codigos):
            try:
                versoes[codigo] = self.ctx.catalogo.atual(codigo)["versao"]
            except ErroConfiguracao as erro:
                raise ErroConfiguracao(
                    f"{erro} — o cartório não decide sem regra catalogada para '{codigo}'."
                ) from erro

        campos_evento = {"canal": canal, "titular": conta.titular_id, "conta": conta.id,
                         "data_obito": data_obito, "relato": relato,
                         "registro": novo_id("REG")}
        doc_evento = self.ctx.cofre.emitir("COMUNICACAO_EVENTO", ator.id, campos=campos_evento)
        doc_obito = self.ctx.cofre.emitir("ATESTADO_OBITO_FICTICIO", ator.id, campos=campos_evento)

        caso = Caso(
            id=novo_id("CAS"), conta_id=conta.id, estado=EstadoCaso.ABERTO, aberto_em=self.ctx.agora(),
            comunicado_por=ator.id, canal=canal, data_obito=data_obito,
            documento_evento_id=doc_evento.id, versao_instrucao=versao.numero, versoes_regra=dict(versoes),
        )
        repo.casos.append(caso)
        doc_evento.caso_id = caso.id
        doc_obito.caso_id = caso.id

        for indicacao in indicacoes:
            beneficiario = repo.pessoa(indicacao.pessoa_id)
            regra = consolidar(
                self.ctx.catalogo.obter(conta.jurisdicao, versoes[conta.jurisdicao]),
                self.ctx.catalogo.obter(beneficiario.jurisdicao, versoes[beneficiario.jurisdicao]),
            )
            menor = beneficiario.idade < regra["idade_maioridade"]
            pleito = Pleito(
                id=novo_id("PLE"), caso_id=caso.id, conta_id=conta.id, beneficiario_id=beneficiario.id,
                percentual=indicacao.percentual, jurisdicao=beneficiario.jurisdicao,
                estado=EstadoPleito.ABERTO, menor=menor, aberto_em=self.ctx.agora(),
                valor_bruto=q2(conta.quantidade * conta.preco_emissao * indicacao.percentual / 100),
                versoes_regra={conta.jurisdicao: versoes[conta.jurisdicao],
                               beneficiario.jurisdicao: versoes[beneficiario.jurisdicao]},
                guardiao_id=(conta.guardianes[0] if menor and conta.guardianes else None),
                documentos=[doc_obito.id],
            )
            repo.pleitos.append(pleito)
            caso.pleitos.append(pleito.id)
            repo.notificacoes.append(Notificacao(
                id=novo_id("NTF"), conta_id=conta.id, destinatario_id=beneficiario.id,
                canal=(beneficiario.canais[0] if beneficiario.canais else "ASSESSOR"),
                mensagem=("Você foi indicado como beneficiário de uma posição que talvez não conheça. "
                          "Procure o cartório digital com um documento de vínculo."),
                instante=self.ctx.agora(), pleito_id=pleito.id,
            ))

        self.ctx.transicionar_conta(conta, EstadoConta.EM_ANALISE_SUCESSORIA, ator,
                                    "CONTA_BLOQUEADA_PARA_ANALISE", {"caso_id": caso.id})
        self.ctx.transicionar_caso(caso, EstadoCaso.EM_ANALISE, ator, "EVENTO_COMUNICADO",
                                   {"canal": canal, "pleitos": len(caso.pleitos),
                                    "documento_evento": doc_evento.id, "atestado": doc_obito.id})
        self.ctx.auditar("NOTIFICACOES_EMITIDAS", ator, conta_id=conta.id, caso_id=caso.id,
                         detalhes={"quantidade": len(caso.pleitos)})
        return caso

    def localizar(self, ator, pleito_id, canal, mensagem):
        self.ctx.guarda.exigir_papel(ator, "caso.localizar")
        pleito = self.ctx.repo.pleito(pleito_id)
        notificacao = Notificacao(
            id=novo_id("NTF"), conta_id=pleito.conta_id, destinatario_id=pleito.beneficiario_id,
            canal=canal, mensagem=mensagem, instante=self.ctx.agora(), pleito_id=pleito.id, entregue=True,
        )
        self.ctx.repo.notificacoes.append(notificacao)
        pleito.ciente = True
        self.ctx.auditar("BENEFICIARIO_LOCALIZADO", ator, conta_id=pleito.conta_id,
                         caso_id=pleito.caso_id, pleito_id=pleito.id,
                         detalhes={"canal": canal, "ciente": True})
        return notificacao

    # ---------- documentos ----------
    def anexar_documento(self, ator, pleito_id, tipo, campos=None):
        self.ctx.guarda.exigir_papel(ator, "pleito.anexar_documento")
        pleito = self.ctx.repo.pleito(pleito_id)
        self.ctx.guarda.exigir_escopo_pleito(ator, pleito)
        if pleito.estado in TERMINAIS_PLEITO:
            raise ErroRegraNegocio(f"Pleito {pleito.id} encerrado ({pleito.estado})")
        if tipo in ("COMUNICACAO_EVENTO", "ATESTADO_OBITO_FICTICIO"):
            raise ErroRegraNegocio("Documentos do evento são emitidos na comunicação do evento")
        campos = dict(campos or {})
        beneficiario = self.ctx.repo.pessoa(pleito.beneficiario_id)
        regra = self.ctx.servicos["decisao"].regra_efetiva(pleito)
        campos.setdefault("beneficiario", beneficiario.id)
        campos.setdefault("titular", self.ctx.repo.conta(pleito.conta_id).titular_id)
        campos.setdefault("conta", pleito.conta_id)
        campos.setdefault("pleito", pleito.id)
        campos.setdefault("jurisdicao", pleito.jurisdicao)
        campos.setdefault("registro", novo_id("REG"))
        score = None
        if tipo == "PROVA_IDENTIDADE":
            score = dec(campos["forcar_score"]) if "forcar_score" in campos else \
                score_biometrico_simulado(beneficiario.id, novo_id("BIO"))
            campos["score"] = str(score)
            campos["limiar"] = str(regra["limiar_biometria"])
            campos["resultado"] = "acima do limiar" if score >= regra["limiar_biometria"] else "abaixo do limiar"
        documento = self.ctx.cofre.emitir(tipo, ator.id, caso_id=pleito.caso_id,
                                          pleito_id=pleito.id, campos=campos, score=score)
        pleito.documentos.append(documento.id)
        self.ctx.auditar("DOCUMENTO_ANEXADO", ator, conta_id=pleito.conta_id, caso_id=pleito.caso_id,
                         pleito_id=pleito.id, detalhes={"documento_id": documento.id, "tipo": tipo,
                                                        "hash": documento.hash_conteudo[:16]})
        if pleito.estado == EstadoPleito.PENDENTE_DOCUMENTOS:
            self.ctx.transicionar_pleito(pleito, EstadoPleito.EM_VERIFICACAO, ator, "VERIFICACAO_REABERTA")
        self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
        return documento

    def conferir_documento(self, ator, documento_id, resultado, observacao=""):
        self.ctx.guarda.exigir_papel(ator, "documento.conferir")
        documento = self.ctx.repo.documento(documento_id)
        if resultado not in ("VERIFICADA", "SUSPEITA"):
            raise ErroRegraNegocio("resultado deve ser VERIFICADA ou SUSPEITA")
        if documento.emitente_id == ator.id:
            raise ErroAutorizacao("Segregação de funções: quem emite não confere o próprio documento")
        if documento.autenticidade == resultado:
            return documento
        self.ctx.cofre.conferir(documento_id, ator.id, resultado, observacao)
        self.ctx.auditar("DOCUMENTO_CONFERIDO", ator, caso_id=documento.caso_id or "",
                         pleito_id=documento.pleito_id or "",
                         detalhes={"documento_id": documento_id, "resultado": resultado})
        if documento.pleito_id:
            self.ctx.servicos["decisao"].reavaliar_interno(documento.pleito_id)
        return documento

    # ---------- confirmações ----------
    def confirmar_vinculo(self, ator, pleito_id, observacao=""):
        self.ctx.guarda.exigir_papel(ator, "pleito.confirmar_vinculo")
        pleito = self.ctx.repo.pleito(pleito_id)
        conta = self.ctx.repo.conta(pleito.conta_id)
        self.ctx.guarda.exigir_testemunha_independente(ator, conta, pleito)
        if pleito.estado in TERMINAIS_PLEITO:
            raise ErroRegraNegocio(f"Pleito encerrado ({pleito.estado})")
        existente = next((c for c in pleito.confirmacoes if c.testemunha_id == ator.id), None)
        if existente:
            self.ctx.auditar("CONFIRMACAO_IDEMPOTENTE", ator, conta_id=conta.id,
                             caso_id=pleito.caso_id, pleito_id=pleito.id,
                             detalhes={"confirmacao_id": existente.id,
                                       "aviso": "mesma pessoa não conta como segunda testemunha"})
            return existente
        assinatura = hash_estrutura({"testemunha": ator.id, "pleito": pleito.id, "instante": self.ctx.agora()})
        documento = self.ctx.cofre.emitir(
            "CONFIRMACAO_TESTEMUNHA", ator.id, caso_id=pleito.caso_id, pleito_id=pleito.id,
            campos={"beneficiario": pleito.beneficiario_id, "conta": conta.id,
                    "observacao": observacao or "Confirmo o vínculo declarado", "assinatura": assinatura},
        )
        confirmacao = Confirmacao(novo_id("CNF"), ator.id, self.ctx.agora(), documento.id, assinatura)
        pleito.confirmacoes.append(confirmacao)
        pleito.documentos.append(documento.id)
        regra = self.ctx.servicos["decisao"].regra_efetiva(pleito)
        distintas = len({c.testemunha_id for c in pleito.confirmacoes})
        if pleito.prazo_contestacao_fim is None and distintas >= regra["confirmacoes_independentes"]:
            fim = self.ctx.relogio.agora() + timedelta(hours=regra["prazo_contestacao_horas"])
            pleito.prazo_contestacao_fim = iso(fim)
            self.ctx.auditar("PRAZO_CONTESTACAO_ABERTO", ator, conta_id=conta.id, caso_id=pleito.caso_id,
                             pleito_id=pleito.id, versao_regra=self.ctx.versao_regra(pleito),
                             detalhes={"fim": pleito.prazo_contestacao_fim,
                                       "horas": regra["prazo_contestacao_horas"]})
        self.ctx.auditar("VINCULO_CONFIRMADO", ator, conta_id=conta.id, caso_id=pleito.caso_id,
                         pleito_id=pleito.id, detalhes={"confirmacao_id": confirmacao.id,
                                                        "distintas": distintas})
        self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
        return confirmacao

    # ---------- contestação ----------
    def contestar(self, ator, pleito_id, motivo, judicial=False):
        self.ctx.guarda.exigir_papel(ator, "pleito.contestar")
        pleito = self.ctx.repo.pleito(pleito_id)
        if pleito.estado in TERMINAIS_PLEITO:
            self.ctx.auditar("CONTESTACAO_ENCAMINHADA_HUMANO", ator, conta_id=pleito.conta_id,
                             caso_id=pleito.caso_id, pleito_id=pleito.id,
                             detalhes={"motivo": motivo, "estado": pleito.estado})
            raise ErroRegraNegocio(
                f"Pleito {pleito.id} já encerrado ({pleito.estado}); contestação segue para via humana"
            )
        documento = self.ctx.cofre.emitir(
            "CONTESTACAO", ator.id, caso_id=pleito.caso_id, pleito_id=pleito.id,
            campos={"pleito": pleito.id, "motivo": motivo, "judicial": "sim" if judicial else "não"},
        )
        contestacao = Contestacao(novo_id("CTT"), ator.id, motivo, self.ctx.agora(),
                                  "JUDICIAL" if judicial else "ABERTA", judicial, documento.id)
        pleito.contestacoes.append(contestacao)
        pleito.documentos.append(documento.id)
        self.ctx.transicionar_pleito(pleito, EstadoPleito.SUSPENSO, ator, "CONTESTACAO_REGISTRADA",
                                     {"contestacao_id": contestacao.id, "judicial": judicial})
        self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
        return contestacao

    def resolver_contestacao(self, ator, contestacao_id, procedente, texto):
        self.ctx.guarda.exigir_papel(ator, "contestacao.resolver")
        for pleito in self.ctx.repo.pleitos:
            contestacao = next((c for c in pleito.contestacoes if c.id == contestacao_id), None)
            if not contestacao:
                continue
            if contestacao.estado in ("RESOLVIDA", "PROCEDENTE"):
                return contestacao
            contestacao.estado = "PROCEDENTE" if procedente else "RESOLVIDA"
            contestacao.resolvida_por = ator.id
            contestacao.decisao = texto
            self.ctx.auditar("CONTESTACAO_DECIDIDA_HUMANO", ator, conta_id=pleito.conta_id,
                             caso_id=pleito.caso_id, pleito_id=pleito.id,
                             detalhes={"contestacao_id": contestacao_id, "procedente": procedente})
            if procedente:
                self.ctx.transicionar_pleito(pleito, EstadoPleito.NEGADO, ator,
                                             "PLEITO_NEGADO_CONTESTACAO_PROCEDENTE")
            else:
                self.ctx.transicionar_pleito(pleito, EstadoPleito.EM_VERIFICACAO, ator,
                                             "CONTESTACAO_IMPROCEDENTE_RETOMA")
                self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
            return contestacao
        raise ErroRegraNegocio(f"Contestação {contestacao_id} não encontrada")

    # ---------- guardião ----------
    def designar_guardiao(self, ator, pleito_id, guardiao_id):
        self.ctx.guarda.exigir_papel(ator, "pleito.designar_guardiao")
        pleito = self.ctx.repo.pleito(pleito_id)
        guardiao = self.ctx.repo.pessoa(guardiao_id)
        if not pleito.menor:
            raise ErroRegraNegocio("Beneficiário maior de idade não precisa de guardião")
        if Papel.GUARDIAO not in guardiao.papeis:
            raise ErroRegraNegocio(f"{guardiao_id} não tem papel GUARDIAO")
        if guardiao_id == pleito.beneficiario_id:
            raise ErroRegraNegocio("Guardião não pode ser o próprio beneficiário")
        documento = self.ctx.cofre.emitir(
            "TERMO_GUARDIAO", ator.id, caso_id=pleito.caso_id, pleito_id=pleito.id,
            campos={"guardiao": guardiao_id, "beneficiario": pleito.beneficiario_id,
                    "idade": self.ctx.repo.pessoa(pleito.beneficiario_id).idade},
        )
        pleito.guardiao_id = guardiao_id
        pleito.documentos.append(documento.id)
        self.ctx.auditar("GUARDIAO_DESIGNADO", ator, conta_id=pleito.conta_id, caso_id=pleito.caso_id,
                         pleito_id=pleito.id, detalhes={"guardiao": guardiao_id, "documento_id": documento.id})
        self.ctx.servicos["decisao"].reavaliar_interno(pleito.id)
        return documento