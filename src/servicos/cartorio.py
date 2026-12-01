"""Fachada thread-safe: toda escrita passa por um lock reentrante + idempotência."""
from __future__ import annotations

import threading

from src.servicos.administracao import ServicoAdministracao
from src.servicos.cadastro import ServicoCadastro
from src.servicos.decisao import ServicoDecisao
from src.servicos.execucao import ServicoExecucao
from src.servicos.sucessao import ServicoSucessao
from src.auditoria.consulta import ServicoAuditoria

# (nome público, serviço, método) — a API do cartório em uma lista legível.
API_PUBLICA = [
    ("indicar_beneficiarios", "cadastro", "indicar"),
    ("revogar_indicacao", "cadastro", "revogar_indicacao"),
    ("historico_instrucoes", "cadastro", "historico"),
    ("definir_testemunhas", "cadastro", "definir_testemunhas"),
    ("substituir_guardiao", "cadastro", "substituir_guardiao"),
    ("prova_de_vida", "cadastro", "prova_de_vida"),
    ("comunicar_evento", "sucessao", "comunicar_evento"),
    ("localizar_beneficiario", "sucessao", "localizar"),
    ("anexar_documento", "sucessao", "anexar_documento"),
    ("conferir_documento", "sucessao", "conferir_documento"),
    ("confirmar_vinculo", "sucessao", "confirmar_vinculo"),
    ("contestar", "sucessao", "contestar"),
    ("resolver_contestacao", "sucessao", "resolver_contestacao"),
    ("designar_guardiao", "sucessao", "designar_guardiao"),
    ("gerar_parecer", "decisao", "gerar_parecer"),
    ("revisar_parecer", "decisao", "revisar"),
    ("escalar_judiciario", "decisao", "escalar"),
    ("simular_saida", "decisao", "simular_saida"),
    ("regra_do_pleito", "decisao", "regra_do_pleito"),
    ("escolher_saida", "execucao", "escolher_saida"),
    ("executar", "execucao", "executar"),
    ("ler_trilha", "auditoria", "ler_trilha"),
    ("verificar_trilha", "auditoria", "verificar_trilha"),
    ("exportar_auditoria", "auditoria", "exportar_auditoria"),
    ("exportar_relatorio_caso", "auditoria", "exportar_relatorio_caso"),
    ("ler_documento", "auditoria", "ler_documento"),
    ("listar_jurisdicoes", "administracao", "listar_jurisdicoes"),
    ("detalhar_jurisdicao", "administracao", "detalhar_jurisdicao"),
    ("importar_jurisdicao", "administracao", "importar_jurisdicao"),
    ("criar_jurisdicao", "administracao", "criar_jurisdicao"),
    ("atualizar_versao_regra", "administracao", "atualizar_versao_regra"),
    ("cotar", "administracao", "cotar"),
    ("livro_ofertas", "administracao", "livro"),
    ("repor_liquidez", "administracao", "repor_liquidez"),
    ("painel", "administracao", "painel"),
]


class Cartorio:
    def __init__(self, ctx):
        self.ctx = ctx
        self._lock = threading.RLock()
        self.cadastro = ServicoCadastro(ctx)
        self.sucessao = ServicoSucessao(ctx)
        self.decisao = ServicoDecisao(ctx)
        self.execucao = ServicoExecucao(ctx)
        self.auditoria = ServicoAuditoria(ctx)
        self.administracao = ServicoAdministracao(ctx)
        ctx.servicos.update({
            "cadastro": self.cadastro, "sucessao": self.sucessao, "decisao": self.decisao,
            "execucao": self.execucao, "auditoria": self.auditoria, "administracao": self.administracao,
        })
        for publico, servico, metodo in API_PUBLICA:
            self._expor(publico, servico, metodo)

    def _expor(self, publico, servico, metodo):
        def wrapper(*args, _servico=servico, _metodo=metodo, **kwargs):
            with self._lock:  # exclusão mútua: uma decisão consistente por vez
                return getattr(getattr(self, _servico), _metodo)(*args, **kwargs)
        wrapper.__name__ = publico
        wrapper.__doc__ = f"Cartorio.{publico} → {servico}.{metodo} (thread-safe)"
        setattr(self, publico, wrapper)

    def avancar_tempo(self, horas=0, dias=0, ator=None):
        with self._lock:
            ator = ator or self.ctx.repo.pessoa("P-ADM")
            return self.administracao.avancar_tempo(ator, horas=horas, dias=dias)