"""Escolha de saída e execução (portabilidade/resgate) com gates + idempotência."""
from __future__ import annotations

from src.nucleo.erros import ErroMercado, ErroRegraNegocio
from src.nucleo.estados import (
    TRANSICOES_CONTA, EstadoCaso, EstadoConta, EstadoPleito, TERMINAIS_PLEITO, pode,
)
from src.nucleo.modelos import Conta, Execucao
from src.nucleo.utilitarios import ZERO, dinheiro, hash_estrutura, novo_id, q2
from src.regras.motor import avaliar
from src.regras.penalidade import calcular


class ServicoExecucao:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------- base de cálculo ----------
    def _posicao_original(self, conta):
        """Posição antes de qualquer execução = saldo atual + já executado nesta conta.

        Evita que o 2º beneficiário receba percentual sobre um saldo já reduzido
        pelo 1º (cada pleito tem direito a % da posição ORIGINAL).
        """
        executado = sum(
            (e.quantidade for e in self.ctx.repo.execucoes if e.conta_id == conta.id), ZERO
        )
        return q2(conta.quantidade + executado)

    # ---------- escolha ----------
    def escolher_saida(self, ator, pleito_id, tipo):
        self.ctx.guarda.exigir_papel(ator, "pleito.escolher_saida")
        pleito = self.ctx.repo.pleito(pleito_id)
        self.ctx.guarda.exigir_dono_saida(ator, pleito)
        if pleito.estado != EstadoPleito.APROVADO:
            raise ErroRegraNegocio(f"Pleito em {pleito.estado}: escolha só após parecer APROVADO")
        regra = self.ctx.servicos["decisao"].regra_efetiva(pleito)
        if tipo not in regra["saidas_permitidas"]:
            campo = "permite_resgate" if tipo == "RESGATE" else "permite_portabilidade"
            raise ErroRegraNegocio(
                f"Saída {tipo} vedada pela regra efetiva ({regra['origens'].get(campo)}). "
                f"Permitidas: {', '.join(regra['saidas_permitidas'])}"
            )
        simulacao = self.calcular(pleito, tipo)
        documento = self.ctx.cofre.emitir(
            "TERMO_ESCOLHA", ator.id, caso_id=pleito.caso_id, pleito_id=pleito.id,
            campos={"beneficiario": pleito.beneficiario_id, "pleito": pleito.id, "saida": tipo,
                    "penalidade": dinheiro(simulacao["penalidade"]),
                    "liquido": dinheiro(simulacao["valor_liquido"])},
        )
        pleito.escolha = tipo
        pleito.documentos.append(documento.id)
        self.ctx.auditar("SAIDA_ESCOLHIDA", ator, conta_id=pleito.conta_id, caso_id=pleito.caso_id,
                         pleito_id=pleito.id, versao_regra=self.ctx.versao_regra(pleito),
                         detalhes={"saida": tipo, "documento_id": documento.id,
                                   "penalidade_estimada": str(simulacao["penalidade"])})
        return documento

    # ---------- cálculo (puro, não muta nada) ----------
    def calcular(self, pleito, tipo) -> dict:
        repo = self.ctx.repo
        conta = repo.conta(pleito.conta_id)
        regra = self.ctx.servicos["decisao"].regra_efetiva(pleito)
        quantidade = q2(self._posicao_original(conta) * pleito.percentual / 100)
        cotacao = self.ctx.mercado.cotar(conta, quantidade)
        bruto = cotacao["bruto"]
        contexto = {
            "valor_bruto": bruto, "dias_restantes": conta.dias_ate_vencimento,
            "percentual": pleito.percentual, "quantidade": quantidade,
            "preco_medio": cotacao["preco_medio"], "preco_emissao": conta.preco_emissao,
            "idade": repo.pessoa(pleito.beneficiario_id).idade,
        }
        avisos = []
        if tipo == "RESGATE":
            penalidade = calcular(regra, contexto)
            taxa = q2(bruto * regra["taxa_mercado_percentual"] / 100)
            liquido = q2(bruto - penalidade["valor"] - taxa)
        else:
            penalidade = {
                "valor": ZERO, "modo": "ISENTA", "formula": "portabilidade mantém a posição",
                "memoria": [], "clausula": regra["origens"].get("permite_portabilidade", "n/d"),
                "explicacao": "Portabilidade não é saída antecipada: não há penalidade.",
                "variaveis": {chave: str(valor) for chave, valor in contexto.items()},
            }
            taxa = q2(bruto * regra["taxa_portabilidade_percentual"] / 100)
            liquido = q2(bruto - taxa)
            avisos.append("Valor líquido é referência da posição transferida, não caixa recebido.")
        if regra["bloqueia_recebimento_direto"]:
            avisos.append(
                f"Recebimento direto vedado ({regra['origens']['bloqueia_recebimento_direto']}): "
                f"destino {regra['destino']}."
            )
        if pleito.menor:
            avisos.append("Beneficiário menor: posição em nome do guardião até maioridade/liberação humana.")
        if not cotacao["integral"]:
            avisos.append(f"Liquidez insuficiente ({cotacao['faltante']} unidades) — vai para avaliação humana.")
        return {
            "tipo": tipo, "quantidade": quantidade, "cotacao": cotacao, "valor_bruto": bruto,
            "penalidade": penalidade["valor"], "penalidade_detalhe": penalidade, "taxa": taxa,
            "valor_liquido": liquido, "destino": regra["destino"], "avisos": avisos,
            "regra": regra,
        }

    # ---------- execução ----------
    def executar(self, ator, pleito_id, chave=None):
        self.ctx.guarda.exigir_papel(ator, "pleito.executar")
        repo = self.ctx.repo
        pleito = repo.pleito(pleito_id)
        self.ctx.guarda.exigir_segregacao_execucao(ator, pleito)
        conta = repo.conta(pleito.conta_id)
        caso = repo.caso(pleito.caso_id)
        chave = chave or (
            f"EXEC:{pleito.id}:{pleito.escolha}:"
            f"{pleito.parecer.versao if pleito.parecer else 0}"
        )
        payload = hash_estrutura({"pleito": pleito.id, "saida": pleito.escolha, "conta": conta.id})

        existente = repo.buscar_idempotente(chave)
        if existente:
            self.ctx.auditar("EXECUCAO_IDEMPOTENTE", ator, conta_id=conta.id, caso_id=caso.id,
                             pleito_id=pleito.id, chave_idempotencia=chave,
                             detalhes={"execucao_id": existente.resultado_id})
            return repo.execucao(existente.resultado_id)
        if pleito.execucao_id:
            raise ErroRegraNegocio(f"Pleito {pleito.id} já executado ({pleito.execucao_id})")

        # ---- gates: recalcula o parecer AGORA (defesa em profundidade) ----
        decisao = self.ctx.servicos["decisao"]
        regra = decisao.regra_efetiva(pleito)
        parecer_fresco = avaliar(decisao.fatos(pleito), regra)
        quantidade_devida = q2(self._posicao_original(conta) * pleito.percentual / 100)
        falhas = []
        if pleito.estado not in (EstadoPleito.APROVADO, EstadoPleito.EM_EXECUCAO):
            falhas.append(f"estado do pleito é {pleito.estado}")
        if caso.estado == EstadoCaso.CANCELADO:
            falhas.append("caso cancelado (prova de vida do titular)")
        if not pleito.escolha:
            falhas.append("beneficiário não escolheu a saída")
        elif pleito.escolha not in regra["saidas_permitidas"]:
            falhas.append(f"saída {pleito.escolha} vedada pela regra efetiva")
        if pleito.menor and not pleito.guardiao_id:
            falhas.append("menor sem guardião designado")
        termos = [d for d in repo.documentos_do_pleito(pleito)
                  if d.tipo == "TERMO_ESCOLHA" and d.autenticidade == "VERIFICADA"]
        if not termos:
            falhas.append("termo de escolha não conferido")
        if quantidade_devida > conta.quantidade:
            falhas.append(f"saldo insuficiente: devido {quantidade_devida}, disponível {conta.quantidade}")
        if parecer_fresco.resultado != "APROVADO":
            falhas.append(parecer_fresco.justificativa)
        if falhas:
            self.ctx.auditar("EXECUCAO_BLOQUEADA", ator, conta_id=conta.id, caso_id=caso.id,
                             pleito_id=pleito.id, versao_regra=self.ctx.versao_regra(pleito),
                             chave_idempotencia=chave, detalhes={"motivos": falhas})
            raise ErroRegraNegocio("Execução bloqueada: " + " | ".join(falhas))

        self.ctx.transicionar_pleito(pleito, EstadoPleito.EM_EXECUCAO, ator, "EXECUCAO_INICIADA",
                                     {"saida": pleito.escolha, "chave": chave})
        simulacao = self.calcular(pleito, pleito.escolha)
        if not simulacao["cotacao"]["integral"]:
            self.ctx.transicionar_pleito(pleito, EstadoPleito.APROVADO, ator,
                                         "EXECUCAO_ABORTADA_LIQUIDEZ",
                                         {"faltante": str(simulacao["cotacao"]["faltante"])})
            raise ErroMercado("Liquidez insuficiente no mercado secundário — nada foi transferido.")

        conta_destino = None
        if pleito.escolha == "RESGATE":
            cotacao = self.ctx.mercado.consumir(conta, simulacao["quantidade"])
            simulacao["cotacao"] = cotacao
            simulacao["valor_bruto"] = cotacao["bruto"]
        else:
            conta_destino = self._criar_conta_destino(pleito, conta, simulacao, regra)

        execucao = Execucao(
            id=novo_id("EXE"), pleito_id=pleito.id, conta_id=conta.id, tipo=pleito.escolha,
            instante=self.ctx.agora(), operador_id=ator.id, quantidade=simulacao["quantidade"],
            valor_bruto=simulacao["valor_bruto"], penalidade=simulacao["penalidade"],
            taxa=simulacao["taxa"], valor_liquido=simulacao["valor_liquido"],
            destino=simulacao["destino"], chave_idempotencia=chave,
            conta_destino_id=conta_destino.id if conta_destino else None,
            detalhes={
                "penalidade": simulacao["penalidade_detalhe"],
                "fills": [{**fill, "preco": str(fill["preco"]), "quantidade": str(fill["quantidade"])}
                          for fill in simulacao["cotacao"]["fills"]],
                "versoes_regra": dict(pleito.versoes_regra),
                "clausulas": regra["origens"], "avisos": simulacao["avisos"],
                "parecer_versao": pleito.parecer.versao,
            },
        )
        execucao.hash = hash_estrutura({"execucao": execucao.id, "pleito": pleito.id,
                                        "liquido": str(execucao.valor_liquido)})
        repo.execucoes.append(execucao)
        pleito.execucao_id = execucao.id
        conta.quantidade = q2(conta.quantidade - execucao.quantidade)
        self.ctx.transicionar_pleito(pleito, EstadoPleito.EXECUTADO, ator, "EXECUCAO_CONCLUIDA",
                                     {"execucao_id": execucao.id, "tipo": execucao.tipo,
                                      "liquido": str(execucao.valor_liquido),
                                      "destino": execucao.destino})
        repo.registrar_idempotente(chave, "pleito.executar", execucao.id, self.ctx.agora(), payload)
        self.ctx.cofre.emitir(
            "COMPROVANTE_EXECUCAO", ator.id, caso_id=caso.id, pleito_id=pleito.id,
            campos={"execucao": execucao.id, "pleito": pleito.id, "saida": execucao.tipo,
                    "quantidade": str(execucao.quantidade), "bruto": dinheiro(execucao.valor_bruto),
                    "penalidade": dinheiro(execucao.penalidade), "taxa": dinheiro(execucao.taxa),
                    "liquido": dinheiro(execucao.valor_liquido), "destino": execucao.destino,
                    "chave": chave},
        )
        self._encerrar(conta, caso, ator)
        return execucao

    def _criar_conta_destino(self, pleito, conta, simulacao, regra):
        titular = pleito.guardiao_id if pleito.menor else pleito.beneficiario_id
        bloqueada = regra["bloqueia_recebimento_direto"]
        nova = Conta(
            id=novo_id("CTA"), titular_id=titular, jurisdicao=pleito.jurisdicao, produto=conta.produto,
            ativo_id=conta.ativo_id, quantidade=simulacao["quantidade"], preco_emissao=conta.preco_emissao,
            dias_ate_vencimento=conta.dias_ate_vencimento,
            estado=EstadoConta.BLOQUEADA_CUSTODIA if bloqueada else EstadoConta.ATIVA,
            criada_em=self.ctx.agora(), origem_conta_id=conta.id,
            guardianes=[pleito.guardiao_id] if pleito.menor and pleito.guardiao_id else [],
            restricao=(f"Recebimento direto vedado por {regra['origens']['bloqueia_recebimento_direto']}; "
                       "liberação depende de representante local e processo humano.") if bloqueada else "",
        )
        self.ctx.repo.contas.append(nova)
        self.ctx.auditar("CONTA_DESTINO_CRIADA", self.ctx.sistema, conta_id=nova.id,
                         caso_id=pleito.caso_id, pleito_id=pleito.id, estado_novo=nova.estado,
                         detalhes={"origem": conta.id, "quantidade": str(nova.quantidade)})
        return nova

    def _encerrar(self, conta, caso, ator):
        pleitos = self.ctx.repo.pleitos_do_caso(caso.id)
        if all(p.estado in TERMINAIS_PLEITO for p in pleitos):
            if self.ctx.pode_caso(caso.estado, EstadoCaso.CONCLUIDO):
                caso.encerrado_em = self.ctx.agora()
                self.ctx.transicionar_caso(caso, EstadoCaso.CONCLUIDO, ator, "CASO_CONCLUIDO")
        elif any(p.estado == EstadoPleito.EXECUTADO for p in pleitos):
            if self.ctx.pode_caso(caso.estado, EstadoCaso.PARCIALMENTE_EXECUTADO):
                self.ctx.transicionar_caso(caso, EstadoCaso.PARCIALMENTE_EXECUTADO, ator,
                                           "CASO_PARCIALMENTE_EXECUTADO")
        alvo = EstadoConta.LIQUIDADA if conta.quantidade <= ZERO else EstadoConta.EM_SUCESSAO
        if conta.estado != alvo and pode(TRANSICOES_CONTA, conta.estado, alvo):
            self.ctx.transicionar_conta(conta, alvo, ator, "CONTA_ATUALIZADA_POS_EXECUCAO",
                                        {"quantidade_restante": str(conta.quantidade)})
        if conta.quantidade > ZERO:
            self.ctx.auditar("RESIDUAL_PENDENTE_HUMANO", ator, conta_id=conta.id, caso_id=caso.id,
                             detalhes={"quantidade": str(conta.quantidade),
                                       "aviso": "destino do residual depende de processo jurídico"})