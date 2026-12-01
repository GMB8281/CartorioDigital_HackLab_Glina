"""Hierarquia de erros do cartório (todos os bloqueios passam por aqui)."""


class ErroCartorio(Exception):
    """Erro base do protótipo."""


class ErroAutorizacao(ErroCartorio):
    """Papel, escopo ou segregação de funções insuficiente."""


class ErroTransicao(ErroCartorio):
    """Transição de estado não prevista na máquina."""


class ErroRegraNegocio(ErroCartorio):
    """Regra de negócio / cláusula fictícia impediu a operação."""


class ErroConfiguracao(ErroCartorio):
    """Jurisdição inválida, ausente ou versão inexistente."""


class ErroDocumento(ErroCartorio):
    """Documento fictício inválido ou não conferido."""


class ErroConcorrencia(ErroCartorio):
    """Chave de idempotência reutilizada com payload diferente."""


class ErroMercado(ErroCartorio):
    """Liquidez insuficiente no mercado secundário simulado."""