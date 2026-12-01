"""Famílias, contas, papéis e livro de ofertas — tudo sintético."""
from __future__ import annotations

from src.nucleo.estados import EstadoConta
from src.nucleo.modelos import Conta, Indicacao, Oferta, Pessoa, VersaoInstrucao
from src.nucleo.utilitarios import dec, hash_estrutura, iso, q2
from src.seguranca.papeis import Papel

CONTA_AUR = "CTA-AUR-01"
CONTA_BOR = "CTA-BOR-02"

# id, nome, papéis, jurisdição, idade, canais, contato fictício
PESSOAS = [
    ("P-SIS", "Automação do cartório", [Papel.SISTEMA], "AUR", 0, [], {}),
    ("P-ADM", "Admin Lab", [Papel.ADMINISTRADOR], "AUR", 40, ["APLICATIVO"], {"email": "admin@lab.invalid"}),
    # Família Valença-Rios (estrutura em Aurória)
    ("P-OTA", "Otávio Valença", [Papel.TITULAR], "AUR", 67, ["APLICATIVO"], {"email": "otavio@lab.invalid"}),
    ("P-MAR", "Marina Valença", [Papel.BENEFICIARIO], "AUR", 34, ["APLICATIVO", "EMAIL"], {"email": "marina@lab.invalid"}),
    ("P-TEO", "Téo Valença", [Papel.BENEFICIARIO], "BOR", 16, ["TELEFONE"], {"telefone": "+000 0000-0016"}),
    ("P-VER", "Vera Rios", [Papel.GUARDIAO], "BOR", 44, ["EMAIL", "TELEFONE"], {"email": "vera@lab.invalid"}),
    ("P-IVO", "Ivo Rios", [Papel.GUARDIAO], "BOR", 47, ["EMAIL"], {"email": "ivo@lab.invalid"}),
    ("P-CEL", "Célia Duarte", [Papel.TESTEMUNHA], "AUR", 52, ["EMAIL"], {"email": "celia@lab.invalid"}),
    ("P-RUI", "Rui Sampaio", [Papel.TESTEMUNHA], "AUR", 61, ["TELEFONE"], {"telefone": "+000 0000-0061"}),
    ("P-NAD", "Nadia Ferraz", [Papel.TESTEMUNHA], "BOR", 39, ["APLICATIVO"], {"email": "nadia@lab.invalid"}),
    # Família Nakamura-Beltrão (estrutura em Boreália)
    ("P-HAN", "Hana Nakamura", [Papel.TITULAR], "BOR", 71, ["APLICATIVO"], {"email": "hana@lab.invalid"}),
    ("P-KEN", "Kenji Nakamura", [Papel.BENEFICIARIO], "AUR", 45, ["EMAIL"], {"email": "kenji@lab.invalid"}),
    ("P-LIA", "Lia Beltrão", [Papel.BENEFICIARIO], "CER", 29, ["ASSESSOR", "TELEFONE"], {"telefone": "+000 0000-0029"}),
    ("P-PAU", "Paulo Beltrão", [Papel.BENEFICIARIO], "BOR", 58, ["CARTA"], {"email": "paulo@lab.invalid"}),
    ("P-MRT", "Marta Ohara", [Papel.TESTEMUNHA], "BOR", 55, ["EMAIL"], {"email": "marta@lab.invalid"}),
    ("P-SER", "Sérgio Uchoa", [Papel.TESTEMUNHA], "AUR", 63, ["TELEFONE"], {"telefone": "+000 0000-0063"}),
    ("P-BIA", "Bianca Teles", [Papel.TESTEMUNHA], "CER", 41, ["EMAIL"], {"email": "bianca@lab.invalid"}),
    # Equipe da estrutura
    ("P-BRU", "Bruno Aguiar", [Papel.ASSESSOR], "AUR", 38, ["APLICATIVO"], {"email": "bruno@lab.invalid"}),
    ("P-IAR", "Iara Lopes", [Papel.CONFERENTE], "AUR", 33, ["APLICATIVO"], {"email": "iara@lab.invalid"}),
    ("P-SOF", "Sofia Kern", [Papel.ANALISTA], "BOR", 36, ["APLICATIVO"], {"email": "sofia@lab.invalid"}),
    ("P-DIE", "Diego Matos", [Papel.OPERADOR], "AUR", 42, ["APLICATIVO"], {"email": "diego@lab.invalid"}),
    ("P-HEL", "Helena Prado", [Papel.AUDITOR], "AUR", 48, ["APLICATIVO"], {"email": "helena@lab.invalid"}),
]

# conta, titular, jurisdição, produto, ativo, quantidade, preço emissão, dias p/ vencimento,
# testemunhas (2 de 3), guardiões substituíveis
CONTAS = [
    (CONTA_AUR, "P-OTA", "AUR", "Título Digital Série D9 — Aurória", "ATV-D9-AUR",
     "120", "1000", 900, ["P-CEL", "P-RUI", "P-NAD"], ["P-VER", "P-IVO"]),
    (CONTA_BOR, "P-HAN", "BOR", "Nota Digital Verde — Boreália", "ATV-NDV-BOR",
     "80", "750", 300, ["P-MRT", "P-SER", "P-BIA"], []),
]

# Histórico de instruções: (conta, versão, motivo, [(pessoa, %, parentesco, status)])
INSTRUCOES = [
    (CONTA_AUR, 1, "Indicação inicial do titular", [
        ("P-MAR", "60", "filha", "ATIVA"),
        ("P-TEO", "40", "filho (menor)", "ATIVA"),
    ]),
    (CONTA_BOR, 1, "Indicação inicial do titular", [
        ("P-KEN", "50", "filho", "ATIVA"),
        ("P-LIA", "30", "sobrinha", "ATIVA"),
        ("P-PAU", "20", "irmão", "ATIVA"),
    ]),
    (CONTA_BOR, 2, "Titular REVOGA a indicação de Paulo e redistribui", [
        ("P-KEN", "60", "filho", "ATIVA"),
        ("P-LIA", "40", "sobrinha", "ATIVA"),
        ("P-PAU", "0", "irmão", "REVOGADA"),
    ]),
]

# Livro de ofertas de COMPRA do mercado secundário simulado (porta para o desafio 9)
OFERTAS = [
    ("ATV-D9-AUR", "1035", "60", "Mesa Secundária Alfa", "AUR"),
    ("ATV-D9-AUR", "1030", "50", "Fundo Beta (fictício)", "AUR"),
    ("ATV-D9-AUR", "1020", "40", "Cooperativa Gama", "AUR"),
    ("ATV-NDV-BOR", "745", "30", "Mesa Secundária Ômega", "BOR"),
    ("ATV-NDV-BOR", "738", "60", "Fundo Delta (fictício)", "BOR"),
]


def semear(repo, relogio) -> None:
    """Popula o repositório com as duas famílias fictícias."""
    instante = iso(relogio.agora())
    for id_, nome, papeis, jurisdicao, idade, canais, contato in PESSOAS:
        repo.pessoas.append(Pessoa(id_, nome, list(papeis), jurisdicao, idade, list(canais), dict(contato)))

    for id_, titular, jur, produto, ativo, qtd, preco, dias, testemunhas, guardianes in CONTAS:
        repo.contas.append(Conta(
            id=id_, titular_id=titular, jurisdicao=jur, produto=produto, ativo_id=ativo,
            quantidade=dec(qtd), preco_emissao=dec(preco), dias_ate_vencimento=dias,
            estado=EstadoConta.ATIVA, criada_em=instante,
            testemunhas=list(testemunhas), guardianes=list(guardianes),
        ))

    for conta_id, numero, motivo, beneficiarios in INSTRUCOES:
        conta = repo.conta(conta_id)
        indicacoes = [
            Indicacao(pid, dec(pct), parentesco, "", status)
            for pid, pct, parentesco, status in beneficiarios
        ]
        anterior = repo.versao_ativa(conta)
        if anterior:
            anterior.ativa = False
        conta.versoes.append(VersaoInstrucao(
            numero=numero, criada_em=instante, criada_por=conta.titular_id, motivo=motivo,
            beneficiarios=indicacoes, revoga_versao=anterior.numero if anterior else None,
            hash_conteudo=hash_estrutura([[i.pessoa_id, str(i.percentual), i.status] for i in indicacoes]),
            ativa=True,
        ))

    for ativo, preco, quantidade, contraparte, jur in OFERTAS:
        repo.ofertas.append(Oferta(
            id=f"OFR-{ativo}-{contraparte.split()[-1].upper()}", ativo_id=ativo,
            preco=dec(preco), quantidade=q2(quantidade), contraparte=contraparte, jurisdicao=jur,
        ))