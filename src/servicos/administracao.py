"""Jurisdições (importar/criar/repinar), mercado, tempo simulado e painel."""
from __future__ import annotations

from src.nucleo.erros import ErroRegraNegocio
from src.nucleo.estados import EstadoPleito
from src.nucleo.utilitarios import dec, iso


class ServicoAdministracao:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---------- jurisdições ----------
    def listar_jurisdicoes(self, ator):
        self.ctx.guarda.exigir_papel(ator, "regras.consultar")
        linhas = []
        for codigo in self.ctx.catalogo.codigos():
            regra = self.ctx.catalogo.atual(codigo)
            linhas.append({
                "codigo": codigo, "nome": regra["nome"], "versao": regra["versao"],
                "confirmacoes": regra["confirmacoes_independentes"],
                "prazo_horas": regra["prazo_contestacao_horas"],
                "revisao_humana": regra["exige_revisao_humana"],
                "bloqueio_direto": regra["bloqueia_recebimento_direto"],
                "saidas": [s for s, ok in (("PORTABILIDADE", regra["permite_portabilidade"]),
                                           ("RESGATE", regra["permite_resgate"])) if ok],
                "versoes": self.ctx.catalogo.versoes(codigo),
            })
        return linhas

    def detalhar_jurisdicao(self, ator, codigo, versao=None):
        self.ctx.guarda.exigir_papel(ator, "regras.consultar")
        return self.ctx.catalogo.obter(codigo, versao)

    def importar_jurisdicao(self, ator, caminho):
        self.ctx.guarda.exigir_papel(ator, "regras.importar")
        regra = self.ctx.catalogo.importar_arquivo(caminho)
        self.ctx.auditar("JURISDICAO_IMPORTADA", ator,
                         versao_regra=f"{regra['codigo']}@{regra['versao']}",
                         detalhes={"codigo": regra["codigo"], "arquivo": caminho,
                                   "confirmacoes": regra["confirmacoes_independentes"]})
        return regra

    def criar_jurisdicao(self, ator, dados):
        self.ctx.guarda.exigir_papel(ator, "regras.importar")
        regra = self.ctx.catalogo.registrar(dados)
        caminho = self.ctx.catalogo.gravar(regra)
        self.ctx.auditar("JURISDICAO_CRIADA", ator,
                         versao_regra=f"{regra['codigo']}@{regra['versao']}",
                         detalhes={"codigo": regra["codigo"], "arquivo": caminho})
        return regra

    def atualizar_versao_regra(self, ator, pleito_id):
        """Reavalia com a versão mais recente — invalida revisão humana anterior."""
        self.ctx.guarda.exigir_papel(ator, "regras.repinar")
        pleito = self.ctx.repo.pleito(pleito_id)
        if pleito.estado == EstadoPleito.EXECUTADO:
            raise ErroRegraNegocio("Pleito já executado: versão da regra é imutável")
        conta = self.ctx.repo.conta(pleito.conta_id)
        anterior = dict(pleito.versoes_regra)
        for codigo in (conta.jurisdicao, pleito.jurisdicao):
            pleito.versoes_regra[codigo] = self.ctx.catalogo.atual(codigo)["versao"]
        if pleito.parecer:
            pleito.parecer.revisao = None
        self.ctx.auditar("REGRA_REPINADA", ator, conta_id=conta.id, caso_id=pleito.caso_id,
                         pleito_id=pleito.id, versao_regra=self.ctx.versao_regra(pleito),
                         detalhes={"anterior": anterior, "nova": dict(pleito.versoes_regra),
                                   "revisao_humana_invalidada": True})
        return self.ctx.servicos["decisao"].gerar_parecer(ator, pleito_id)

    # ---------- mercado ----------
    def cotar(self, ator, conta_id, quantidade):
        self.ctx.guarda.exigir_papel(ator, "mercado.consultar")
        conta = self.ctx.repo.conta(conta_id)
        return self.ctx.mercado.cotar(conta, dec(quantidade))

    def livro(self, ator, conta_id):
        self.ctx.guarda.exigir_papel(ator, "mercado.consultar")
        return self.ctx.mercado.livro(self.ctx.repo.conta(conta_id))

    def repor_liquidez(self, ator, ofertas):
        self.ctx.guarda.exigir_papel(ator, "mercado.repor")
        criadas = self.ctx.mercado.repor(ofertas)
        self.ctx.auditar("LIQUIDEZ_REPOSTA", ator,
                         detalhes={"ofertas": len(criadas), "ativo": ofertas[0]["ativo_id"] if ofertas else ""})
        return criadas

    # ---------- tempo / painel ----------
    def avancar_tempo(self, ator, horas=0, dias=0):
        self.ctx.guarda.exigir_papel(ator, "sistema.tempo")
        instante = iso(self.ctx.relogio.avancar(horas=horas, dias=dias))
        self.ctx.auditar("RELOGIO_SIMULADO_AVANCADO", ator, detalhes={"horas": horas, "dias": dias,
                                                                    "instante": instante})
        return instante

    def painel(self, ator):
        self.ctx.guarda.exigir_papel(ator, "caso.consultar")
        repo = self.ctx.repo
        return {
            "instante": self.ctx.agora(),
            "contas": [[c.id, repo.pessoa(c.titular_id).nome, c.jurisdicao, c.estado,
                        str(c.quantidade), str(repo.total_percentual(c)) + "%"] for c in repo.contas],
            "casos": [[c.id, c.conta_id, c.estado, str(len(c.pleitos)), c.canal] for c in repo.casos],
            "pleitos": [[p.id, p.caso_id, p.beneficiario_id, str(p.percentual) + "%", p.jurisdicao,
                         p.estado, p.parecer.resultado if p.parecer else "-", p.execucao_id or "-"]
                        for p in repo.pleitos],
            "execucoes": [[e.id, e.pleito_id, e.tipo, str(e.valor_liquido), e.destino] for e in repo.execucoes],
        }