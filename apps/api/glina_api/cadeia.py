"""Leitura da Sepolia por JSON-RPC, sem chaves e sem métodos de escrita.

Só `eth_call` e `eth_chainId` saem daqui. A checagem das três pernas repete a função
`_checkLegs` do `SecondaryMarket`, com o mercado como operador, para que a resposta do agente
seja a mesma que a liquidação daria no bloco consultado.
"""

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from Crypto.Hash import keccak

from .explicacoes import MOTIVOS

SEPOLIA = 11155111
RPC_PADRAO = "https://ethereum-sepolia-rpc.publicnode.com"
MANIFESTO = Path(__file__).resolve().parents[3] / "contracts" / "deployments" / "sepolia-manifest.json"
METODOS_PERMITIDOS = frozenset({"eth_call", "eth_chainId"})
MOEDAS = ("EUR", "USD", "GBP")
STATUS = ("None", "Open", "Cancelled", "Expired", "Executed", "Void")
ENDERECO = re.compile(r"^0x[0-9a-fA-F]{40}$")
MAX_OFERTAS_LIDAS = 40
# Índices do enum `CompliantToken.Reason`, na ordem do catálogo (testada contra o fonte).
MOTIVO = {nome: indice for indice, nome in enumerate(MOTIVOS)}


class FalhaCadeia(Exception):
    """A rede não respondeu ou respondeu fora do formato esperado."""


def seletor(assinatura: str) -> bytes:
    return keccak.new(digest_bits=256, data=assinatura.encode()).digest()[:4]


def _palavra_uint(valor: int) -> bytes:
    if not 0 <= valor < 2**256:
        raise ValueError("valor fora de uint256")
    return valor.to_bytes(32, "big")


def _palavra_endereco(endereco: str) -> bytes:
    if not ENDERECO.match(endereco):
        raise ValueError("endereço inválido")
    return bytes(12) + bytes.fromhex(endereco[2:])


def codificar(assinatura: str, *args) -> str:
    corpo = b"".join(_palavra_endereco(a) if isinstance(a, str) else _palavra_uint(a) for a in args)
    return "0x" + (seletor(assinatura) + corpo).hex()


def palavras(retorno: str) -> list[int]:
    dados = bytes.fromhex(retorno.removeprefix("0x"))
    if len(dados) % 32:
        raise FalhaCadeia("retorno com tamanho inesperado")
    return [int.from_bytes(dados[i:i + 32], "big") for i in range(0, len(dados), 32)]


def endereco(palavra: int) -> str:
    return "0x" + palavra.to_bytes(32, "big")[12:].hex()


@dataclass(frozen=True)
class Oferta:
    id: int
    vendedor: str
    expira_em: int
    status: str
    ativo: str
    moeda: str | None
    quantidade: int  # centavos da moeda
    preco_pedido: int  # centavos de BRL por unidade inteira da moeda


@dataclass(frozen=True)
class Perna:
    perna: str
    ok: bool
    motivo: int


def bruto(quantidade: int, preco: int) -> int:
    """ceil(quantidade * preço / 10^2), como `_gross` (moedas com 2 casas)."""
    return -(-quantidade * preco // 100)


def tarifa(valor_bruto: int, fee_bps: int) -> int:
    """ceil(bruto * feeBps / 10_000), como `_fee`."""
    return -(-valor_bruto * fee_bps // 10_000)


class Cadeia:
    def __init__(self, rpc_url: str | None = None, manifesto: Path | None = None, timeout: float = 8.0):
        self.rpc_url = rpc_url or os.getenv("SEPOLIA_READ_RPC_URL") or RPC_PADRAO
        dados = json.loads((manifesto or MANIFESTO).read_text(encoding="utf-8"))
        if dados.get("chainId") != SEPOLIA:
            raise ValueError("manifesto fora da Sepolia")
        self.enderecos = {nome: valor.lower() for nome, valor in dados["addresses"].items()}
        self.moeda_por_ativo = {self.enderecos[m.lower()]: m for m in MOEDAS}
        self.timeout = timeout

    # ------------------------------------------------------------------ transporte

    def _rpc(self, pedidos: list[tuple[str, list]]) -> list:
        for metodo, _ in pedidos:
            if metodo not in METODOS_PERMITIDOS:
                raise PermissionError(f"método {metodo} não permitido")
        corpo = json.dumps([{"jsonrpc": "2.0", "id": i, "method": m, "params": p}
                            for i, (m, p) in enumerate(pedidos)]).encode()
        pedido = urllib.request.Request(self.rpc_url, data=corpo, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=self.timeout) as resposta:
                respostas = json.loads(resposta.read())
        except Exception as erro:  # rede, TLS, JSON
            raise FalhaCadeia("RPC indisponível") from erro
        if not isinstance(respostas, list):
            raise FalhaCadeia("RPC respondeu fora do formato de lote")
        por_id = {r.get("id"): r for r in respostas if isinstance(r, dict)}
        resultados = []
        for i in range(len(pedidos)):
            item = por_id.get(i)
            if not item or "result" not in item:
                raise FalhaCadeia("chamada recusada pela RPC")
            resultados.append(item["result"])
        return resultados

    def chamadas(self, lista: list[tuple[str, str]], bloco: str = "latest") -> list[list[int]]:
        resultados = self._rpc([("eth_call", [{"to": para, "data": dados}, bloco]) for para, dados in lista])
        return [palavras(r) for r in resultados]

    def conferir_rede(self) -> None:
        if int(self._rpc([("eth_chainId", [])])[0], 16) != SEPOLIA:
            raise FalhaCadeia("RPC fora da Sepolia")

    # ------------------------------------------------------------------ mercado

    def mercado(self) -> dict:
        m = self.enderecos["market"]
        contagem, fee, destinatario, pausado = self.chamadas([
            (m, codificar("offerCount()")), (m, codificar("feeBps()")),
            (m, codificar("feeRecipient()")), (m, codificar("paused()")),
        ])
        return {"ofertas": contagem[0], "fee_bps": fee[0], "destinatario_tarifa": endereco(destinatario[0]),
                "pausado": bool(pausado[0])}

    def ofertas(self, ids: list[int]) -> list[Oferta]:
        if not ids:
            return []
        m = self.enderecos["market"]
        brutos = self.chamadas([(m, codificar("getOffer(uint256)", i)) for i in ids])
        ofertas = []
        for i, w in zip(ids, brutos, strict=True):
            if len(w) != 7:
                raise FalhaCadeia("getOffer com formato inesperado")
            vendedor, expira, _armazenado, ativo, quantidade, preco, status = w
            if vendedor == 0:
                continue
            ativo_hex = endereco(ativo)
            ofertas.append(Oferta(i, endereco(vendedor), expira, STATUS[status] if status < len(STATUS) else "?",
                                  ativo_hex, self.moeda_por_ativo.get(ativo_hex), quantidade, preco))
        return ofertas

    def ofertas_abertas(self, moeda: str | None = None) -> tuple[dict, list[Oferta]]:
        estado = self.mercado()
        total = estado["ofertas"]
        ids = list(range(total, max(0, total - MAX_OFERTAS_LIDAS), -1))
        abertas = [o for o in self.ofertas(ids) if o.status == "Open" and o.moeda
                   and (moeda is None or o.moeda == moeda)]
        return estado, abertas

    # ------------------------------------------------------------------ pernas

    def pernas(self, oferta: Oferta, comprador: str, preco: int, estado: dict) -> tuple[int, int, list[Perna]]:
        """Mesma ordem e mesmas leituras de `_checkLegs`, com o mercado como operador."""
        m, brl = self.enderecos["market"], self.enderecos["brl"]
        valor_bruto = bruto(oferta.quantidade, preco)
        valor_tarifa = tarifa(valor_bruto, estado["fee_bps"])
        total = valor_bruto + valor_tarifa
        sig = "canTransferFrom(address,address,address,uint256)"
        ativo, pagamento, taxa, saldo, livre, allowance = self.chamadas([
            (oferta.ativo, codificar(sig, m, oferta.vendedor, comprador, oferta.quantidade)),
            (brl, codificar(sig, m, comprador, oferta.vendedor, valor_bruto)),
            (brl, codificar(sig, m, comprador, estado["destinatario_tarifa"], valor_tarifa)),
            (brl, codificar("balanceOf(address)", comprador)),
            (brl, codificar("unlockedBalanceOf(address)", comprador)),
            (brl, codificar("allowance(address,address)", comprador, m)),
        ])
        pernas = [Perna("ATIVO", bool(ativo[0]), ativo[1]), Perna("PAGAMENTO", bool(pagamento[0]), pagamento[1])]
        if valor_tarifa:
            perna_taxa = Perna("TARIFA", bool(taxa[0]), taxa[1])
            if perna_taxa.ok:
                for valor, motivo in ((saldo[0], MOTIVO["INSUFFICIENT_BALANCE"]),
                                      (livre[0], MOTIVO["LOCKUP_ACTIVE"]),
                                      (allowance[0], MOTIVO["INSUFFICIENT_ALLOWANCE"])):
                    if valor < total:
                        perna_taxa = Perna("TARIFA", False, motivo)
                        break
            pernas.append(perna_taxa)
        return valor_bruto, valor_tarifa, pernas
