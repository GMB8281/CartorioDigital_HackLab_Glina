"""Consulta/exportação da trilha com autorização (analista só vê versão redigida)."""
from __future__ import annotations

import os

from src.arquivos.exportacao import caso_markdown, salvar_texto, trilha_jsonl
from src.nucleo.erros import ErroAutorizacao
from src.seguranca.papeis import Papel


class ServicoAuditoria:
    def __init__(self, ctx):
        self.ctx = ctx

    def ler_trilha(self, ator, filtros: dict | None = None) -> list[dict]:
        self.ctx.guarda.exigir_papel(ator, "auditoria.ler")
        filtros = filtros or {}
        registros = self.ctx.trilha.filtrar(**filtros)
        completa = Papel.AUDITOR in ator.papeis
        self.ctx.auditar("AUDITORIA_CONSULTADA", ator,
                         detalhes={"quantidade": len(registros), "visao": "COMPLETA" if completa else "REDIGIDA"})
        if completa:
            from src.arquivos.persistencia import codificar
            return [codificar(r) for r in registros]
        return [self.ctx.trilha.redigido(r) for r in registros]

    def verificar_trilha(self, ator) -> dict:
        self.ctx.guarda.exigir_papel(ator, "auditoria.verificar")
        problemas = self.ctx.trilha.verificar_integridade()
        self.ctx.auditar("AUDITORIA_VERIFICADA", ator,
                         detalhes={"registros": len(self.ctx.trilha.registros), "problemas": len(problemas)})
        return {"integra": not problemas, "registros": len(self.ctx.trilha.registros), "problemas": problemas}

    def exportar_auditoria(self, ator, caminho: str, redigida: bool = True) -> str:
        self.ctx.guarda.exigir_papel(ator, "auditoria.exportar")
        destino = trilha_jsonl(self.ctx.trilha, caminho, redigida)
        self.ctx.auditar("AUDITORIA_EXPORTADA", ator,
                         detalhes={"arquivo": os.path.basename(destino), "redigida": redigida})
        return destino

    def exportar_relatorio_caso(self, ator, caso_id: str, caminho: str | None = None) -> str:
        self.ctx.guarda.exigir_papel(ator, "auditoria.exportar")
        caso = self.ctx.repo.caso(caso_id)
        destino = caminho or os.path.join("data", "exportacoes", f"caso-{caso.id}.md")
        salvar_texto(destino, caso_markdown(self.ctx.repo, caso_id))
        self.ctx.auditar("RELATORIO_CASO_EXPORTADO", ator, caso_id=caso_id,
                         detalhes={"arquivo": os.path.basename(destino)})
        return destino

    def ler_documento(self, ator, documento_id: str) -> str:
        self.ctx.guarda.exigir_papel(ator, "documento.ler")
        texto = self.ctx.cofre.ler(documento_id)
        self.ctx.auditar("DOCUMENTO_LIDO", ator, detalhes={"documento_id": documento_id})
        return texto

    def exigir_auditor(self, ator):
        if Papel.AUDITOR not in ator.papeis:
            raise ErroAutorizacao("Somente AUDITOR acessa a trilha completa")