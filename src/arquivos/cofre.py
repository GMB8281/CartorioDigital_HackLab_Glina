"""Cofre de documentos FICTÍCIOS: emite texto, calcula hash, guarda autenticidade."""
from __future__ import annotations

import os
from collections import defaultdict

from src.nucleo.erros import ErroDocumento
from src.nucleo.modelos import Documento
from src.nucleo.utilitarios import hash_texto, iso, novo_id

CABECALHO = (
    "=== DOCUMENTO FICTÍCIO — LABORATÓRIO DE HACKATHON ===\n"
    "Sem validade legal. Dados sintéticos. Não use certidões ou biometria reais.\n"
    "Autenticidade ≠ validade da regra ≠ autorização da operação.\n"
    "---------------------------------------------------------------\n"
)

MODELOS_TEXTO = {
    "COMUNICACAO_EVENTO": ("Comunicação de evento sucessório", """
Comunicante: {emitente}
Canal: {canal}
Titular: {titular}
Conta/estrutura: {conta}
Data do evento (informada): {data_obito}
Relato: {relato}
"""),
    "ATESTADO_OBITO_FICTICIO": ("Atestado de óbito FICTÍCIO", """
Nome do titular: {titular}
Data informada do óbito: {data_obito}
Emitente fictício: {emitente}
Registro fictício: {registro}
Observação: documento sintético, gerado pelo próprio protótipo.
"""),
    "COMPROVACAO_VINCULO": ("Comprovação de vínculo (fictícia)", """
Beneficiário: {beneficiario}
Vínculo declarado: {vinculo}
Titular: {titular}
Documento de referência (sintético): {registro}
"""),
    "PROVA_IDENTIDADE": ("Prova de identidade SIMULADA", """
Beneficiário: {beneficiario}
Método: comparação biométrica SIMULADA (nenhum dado real)
Score simulado: {score}
Limiar da jurisdição: {limiar}
Resultado técnico: {resultado}
Este score não prova identidade no mundo real.
"""),
    "CONFIRMACAO_TESTEMUNHA": ("Confirmação de pessoa de confiança", """
Testemunha: {emitente}
Beneficiário confirmado: {beneficiario}
Conta: {conta}
Declaração: {observacao}
Assinatura simulada (hash): {assinatura}
"""),
    "TERMO_GUARDIAO": ("Termo de guardião (fictício)", """
Guardião: {guardiao}
Beneficiário menor: {beneficiario}
Idade do beneficiário: {idade}
Aceite registrado por: {emitente}
Nomeação real depende de processo jurídico/humano.
"""),
    "AUTORIZACAO_LOCAL": ("Autorização local fictícia", """
Jurisdição: {jurisdicao}
Representante local: {representante}
Beneficiário: {beneficiario}
Efeito: autoriza custódia local; não libera recebimento direto.
"""),
    "TERMO_ESCOLHA": ("Termo de escolha de saída", """
Beneficiário: {beneficiario}
Pleito: {pleito}
Saída escolhida: {saida}
Penalidade estimada: {penalidade}
Valor líquido estimado: {liquido}
Escolha registrada por: {emitente}
"""),
    "CONTESTACAO": ("Contestação (fictícia)", """
Contestante: {emitente}
Pleito: {pleito}
Motivo: {motivo}
Natureza judicial: {judicial}
Efeito: suspende o pleito até decisão humana.
"""),
    "PROVA_DE_VIDA": ("Prova de vida do titular (fictícia)", """
Titular: {titular}
Conta: {conta}
Observação: {observacao}
Efeito: cancela o caso sucessório em curso; execuções já feitas exigem reversão humana.
"""),
    "PARECER_COMPLIANCE": ("Parecer de compliance (regra fictícia)", """
Pleito: {pleito}
Resultado: {resultado}
Justificativa: {justificativa}
Versões de regra: {versoes}
"""),
    "COMPROVANTE_EXECUCAO": ("Comprovante de execução", """
Execução: {execucao}
Pleito: {pleito}
Tipo: {saida}
Quantidade: {quantidade}
Bruto: {bruto} | Penalidade: {penalidade} | Taxa: {taxa} | Líquido: {liquido}
Destino: {destino}
Operador: {emitente}
Chave de idempotência: {chave}
"""),
}


class CofreDocumentos:
    def __init__(self, diretorio: str, repo, relogio):
        self.diretorio = diretorio
        self.repo = repo
        self.relogio = relogio
        os.makedirs(diretorio, exist_ok=True)

    def emitir(self, tipo: str, emitente_id: str, *, caso_id=None, pleito_id=None,
               campos: dict | None = None, score=None) -> Documento:
        if tipo not in MODELOS_TEXTO:
            raise ErroDocumento(f"Tipo de documento desconhecido: {tipo}")
        titulo, corpo = MODELOS_TEXTO[tipo]
        dados = defaultdict(str, {"emitente": emitente_id, **(campos or {})})
        texto = CABECALHO + titulo.upper() + "\n" + corpo.format_map(dados)
        identificador = novo_id("DOC")
        caminho = os.path.join(self.diretorio, f"{identificador}.txt")
        with open(caminho, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
        documento = Documento(
            id=identificador, tipo=tipo, emitente_id=emitente_id, caminho=caminho,
            hash_conteudo=hash_texto(texto), registrado_em=iso(self.relogio.agora()),
            caso_id=caso_id, pleito_id=pleito_id, score_biometrico=score,
        )
        self.repo.documentos.append(documento)
        return documento

    def conferir(self, documento_id: str, conferente_id: str, resultado: str, observacao: str = "") -> Documento:
        documento = self.repo.documento(documento_id)
        documento.autenticidade = resultado
        documento.conferido_por = conferente_id
        documento.observacao = observacao
        return documento

    def ler(self, documento_id: str) -> str:
        documento = self.repo.documento(documento_id)
        with open(documento.caminho, "r", encoding="utf-8") as arquivo:
            conteudo = arquivo.read()
        if hash_texto(conteudo) != documento.hash_conteudo:
            raise ErroDocumento(f"Documento {documento_id} foi adulterado (hash divergente)")
        return conteudo