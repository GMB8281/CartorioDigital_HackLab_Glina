"""Modelos de domínio — dados sintéticos, sem PII real."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

TIPOS_DOCUMENTO = [
    "COMUNICACAO_EVENTO",
    "ATESTADO_OBITO_FICTICIO",
    "COMPROVACAO_VINCULO",
    "PROVA_IDENTIDADE",
    "CONFIRMACAO_TESTEMUNHA",
    "TERMO_GUARDIAO",
    "AUTORIZACAO_LOCAL",
    "TERMO_ESCOLHA",
    "CONTESTACAO",
    "PROVA_DE_VIDA",
    "PARECER_COMPLIANCE",
    "COMPROVANTE_EXECUCAO",
]
CANAIS_CONTATO = ["APLICATIVO", "EMAIL", "TELEFONE", "ASSESSOR", "CARTA"]
TIPOS_SAIDA = ["PORTABILIDADE", "RESGATE"]
AUTENTICIDADE = ["NAO_VERIFICADA", "VERIFICADA", "SUSPEITA"]


@dataclass
class Pessoa:
    id: str
    nome: str
    papeis: list[str]
    jurisdicao: str
    idade: int
    canais: list[str] = field(default_factory=list)
    contato: dict = field(default_factory=dict)


@dataclass
class Indicacao:
    pessoa_id: str
    percentual: Decimal
    parentesco: str = ""
    observacao: str = ""
    status: str = "ATIVA"


@dataclass
class VersaoInstrucao:
    numero: int
    criada_em: str
    criada_por: str
    motivo: str
    beneficiarios: list[Indicacao]
    revoga_versao: int | None
    hash_conteudo: str
    ativa: bool = True


@dataclass
class Conta:
    id: str
    titular_id: str
    jurisdicao: str
    produto: str
    ativo_id: str
    quantidade: Decimal
    preco_emissao: Decimal
    dias_ate_vencimento: int
    estado: str
    criada_em: str
    versoes: list[VersaoInstrucao] = field(default_factory=list)
    testemunhas: list[str] = field(default_factory=list)
    guardianes: list[str] = field(default_factory=list)
    origem_conta_id: str | None = None
    restricao: str = ""


@dataclass
class Documento:
    id: str
    tipo: str
    emitente_id: str
    caminho: str
    hash_conteudo: str
    registrado_em: str
    caso_id: str | None = None
    pleito_id: str | None = None
    autenticidade: str = "NAO_VERIFICADA"
    conferido_por: str | None = None
    score_biometrico: Decimal | None = None
    observacao: str = ""


@dataclass
class Confirmacao:
    id: str
    testemunha_id: str
    instante: str
    documento_id: str
    assinatura: str


@dataclass
class Contestacao:
    id: str
    autor_id: str
    motivo: str
    instante: str
    estado: str = "ABERTA"
    judicial: bool = False
    documento_id: str | None = None
    resolvida_por: str | None = None
    decisao: str = ""


@dataclass
class ItemParecer:
    codigo: str
    descricao: str
    cumprido: bool
    origem: str
    bloqueante: bool = True
    detalhe: str = ""


@dataclass
class Parecer:
    versao: int
    instante: str
    resultado: str
    justificativa: str
    itens: list[ItemParecer]
    regra: dict
    versoes_regra: dict
    destino: str
    saidas_permitidas: list[str]
    estado_sugerido: str
    revisao: dict | None = None

    def pendentes(self) -> list[str]:
        return [i.codigo for i in self.itens if i.bloqueante and not i.cumprido]


@dataclass
class Pleito:
    id: str
    caso_id: str
    conta_id: str
    beneficiario_id: str
    percentual: Decimal
    jurisdicao: str
    estado: str
    menor: bool
    aberto_em: str
    valor_bruto: Decimal
    versoes_regra: dict = field(default_factory=dict)
    guardiao_id: str | None = None
    ciente: bool = False
    documentos: list[str] = field(default_factory=list)
    confirmacoes: list[Confirmacao] = field(default_factory=list)
    contestacoes: list[Contestacao] = field(default_factory=list)
    parecer: Parecer | None = None
    prazo_contestacao_fim: str | None = None
    escolha: str | None = None
    execucao_id: str | None = None
    historico: list[dict] = field(default_factory=list)


@dataclass
class Caso:
    id: str
    conta_id: str
    estado: str
    aberto_em: str
    comunicado_por: str
    canal: str
    data_obito: str
    documento_evento_id: str
    versao_instrucao: int
    versoes_regra: dict = field(default_factory=dict)
    pleitos: list[str] = field(default_factory=list)
    encerrado_em: str | None = None
    motivo_encerramento: str = ""


@dataclass
class Execucao:
    id: str
    pleito_id: str
    conta_id: str
    tipo: str
    instante: str
    operador_id: str
    quantidade: Decimal
    valor_bruto: Decimal
    penalidade: Decimal
    taxa: Decimal
    valor_liquido: Decimal
    destino: str
    chave_idempotencia: str
    conta_destino_id: str | None = None
    detalhes: dict = field(default_factory=dict)
    hash: str = ""


@dataclass
class Oferta:
    id: str
    ativo_id: str
    preco: Decimal
    quantidade: Decimal
    contraparte: str
    jurisdicao: str


@dataclass
class Notificacao:
    id: str
    conta_id: str
    destinatario_id: str
    canal: str
    mensagem: str
    instante: str
    pleito_id: str | None = None
    entregue: bool = False


@dataclass
class RegistroIdempotencia:
    chave: str
    operacao: str
    resultado_id: str
    instante: str
    hash_requisicao: str