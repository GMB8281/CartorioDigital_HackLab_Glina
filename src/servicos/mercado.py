"""Mercado secundário SIMULADO — porta de integração para o desafio 9."""
from __future__ import annotations

from src.nucleo.erros import ErroMercado
from src.nucleo.modelos import Oferta
from src.nucleo.utilitarios import ZERO, dec, novo_id, q2


class MercadoSecundario:
    """Troque esta classe por um adaptador HTTP do desafio 9 sem tocar nos serviços."""

    def __init__(self, repo):
        self.repo = repo

    def livro(self, conta) -> list:
        return sorted(
            [o for o in self.repo.ofertas if o.ativo_id == conta.ativo_id and o.quantidade > ZERO],
            key=lambda o: (-o.preco, o.id),
        )

    def cotar(self, conta, quantidade) -> dict:
        quantidade = q2(quantidade)
        restante, bruto, fills = quantidade, ZERO, []
        for oferta in self.livro(conta):
            if restante <= ZERO:
                break
            pega = min(restante, oferta.quantidade)
            fills.append({"oferta_id": oferta.id, "preco": oferta.preco, "quantidade": pega,
                          "contraparte": oferta.contraparte})
            bruto += pega * oferta.preco
            restante -= pega
        return {
            "quantidade": quantidade, "integral": restante <= ZERO, "bruto": q2(bruto),
            "preco_medio": q2(bruto / quantidade) if quantidade > ZERO and bruto > ZERO else ZERO,
            "faltante": q2(max(restante, ZERO)), "fills": fills,
        }

    def consumir(self, conta, quantidade) -> dict:
        cotacao = self.cotar(conta, quantidade)
        if not cotacao["integral"]:
            raise ErroMercado(
                f"Liquidez insuficiente: faltam {cotacao['faltante']} unidades. "
                "Execução parcial não é automática — segue para avaliação humana."
            )
        for fill in cotacao["fills"]:
            oferta = self.repo.oferta(fill["oferta_id"])
            oferta.quantidade = q2(oferta.quantidade - fill["quantidade"])
        return cotacao

    def repor(self, ofertas: list[dict]) -> list:
        criadas = []
        for item in ofertas:
            oferta = Oferta(
                id=novo_id("OFR"), ativo_id=item["ativo_id"], preco=dec(item["preco"]),
                quantidade=q2(item["quantidade"]), contraparte=item.get("contraparte", "Mesa simulada"),
                jurisdicao=item.get("jurisdicao", "AUR"),
            )
            self.repo.ofertas.append(oferta)
            criadas.append(oferta)
        return criadas