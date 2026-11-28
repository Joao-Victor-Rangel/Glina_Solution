import re
from pathlib import Path

import pytest

from glina_api.explicacoes import (
    ERROS,
    MOTIVOS,
    EntradaInvalida,
    decodificar_retorno,
    explicar_retorno,
)


CONTRATOS = Path(__file__).resolve().parents[3] / "contracts" / "src"


def test_catalogo_cobre_exatamente_o_codigo_solidity():
    fontes = {
        p.stem: re.sub(r"/\*.*?\*/|//[^\n]*", "", p.read_text(encoding="utf-8"), flags=re.S)
        for p in CONTRATOS.glob("*.sol")
    }
    membros = re.search(r"enum Reason\s*\{([^}]+)\}", fontes["CompliantToken"]).group(1)
    assert tuple(MOTIVOS) == tuple(m.strip() for m in membros.split(",") if m.strip())
    declaracoes = {
        (contrato, erro)
        for contrato, fonte in fontes.items()
        for erro in re.findall(r"\berror\s+(\w+)\s*\([^)]*\)\s*;", fonte)
    }
    assert set(ERROS) == {nome for _, nome in declaracoes}
    assert {entrada.codigo for entrada in MOTIVOS.values()} == set(MOTIVOS)
    assert {entrada.codigo for entrada in ERROS.values()} == set(ERROS)


def retorno(seletor, *palavras):
    return "0x" + seletor + "".join(f"{p:064x}" if isinstance(p, int) else p.zfill(64) for p in palavras)


@pytest.mark.parametrize(
    "seletor,assinatura,palavras,esperado",
    [
        ("e7792495", "TokenPaused()", (), ()),
        ("46c62cd3", "WalletNotApproved(address)", ("ab" * 20,), ("0x" + "ab" * 20,)),
        ("5e23ca68", "InvalidExpiry(uint64)", (1700000000,), (1700000000,)),
        ("492974ad", "ReserveStale(uint64,uint256)", (7, 2**255), (7, 2**255)),
        ("778cfe40", "OfferTermsMismatch(bytes32,bytes32)", ("00" + "aa" * 31, "fe" * 32),
         ("0x00" + "aa" * 31, "0x" + "fe" * 32)),
        ("0d31c719", "OfferNotOpen(uint256,uint8)", (17, 3), (17, 3)),
        ("813f52be", "SettlementBlocked(uint8,uint8)", (2, 8), (2, 8)),
    ],
)
def test_seletor_e_argumentos_abi(seletor, assinatura, palavras, esperado):
    dados = retorno(seletor, *palavras)
    erro = decodificar_retorno(dados)
    assert erro.assinatura == assinatura
    assert erro.argumentos == esperado
    assert explicar_retorno(dados).codigo == assinatura.split("(")[0]


def test_prefixo_hexadecimal_opcional():
    assert explicar_retorno("E7792495") == explicar_retorno("0XE7792495") == ERROS["TokenPaused"]


@pytest.mark.parametrize(
    "dados,codigo",
    [
        ("0xdeadbeef", "ERRO_DESCONHECIDO"),
        ("0xf", "DADOS_INVALIDOS"),
        ("0x12 34", "DADOS_INVALIDOS"),
        (retorno("e7792495", 1), "DADOS_INVALIDOS"),
        (retorno("46c62cd3", 2**160), "DADOS_INVALIDOS"),
        (retorno("46c62cd3"), "DADOS_INVALIDOS"),
        (retorno("5e23ca68", 2**64), "DADOS_INVALIDOS"),
        (retorno("813f52be", 2, 256), "DADOS_INVALIDOS"),
        (retorno("813f52be", 4, 8), "DADOS_INVALIDOS"),
        (retorno("813f52be", 2, 16), "DADOS_INVALIDOS"),
    ],
)
def test_decodificador_rejeita_dados_invalidos(dados, codigo):
    with pytest.raises(EntradaInvalida) as erro:
        decodificar_retorno(dados)
    assert erro.value.codigo == codigo


def test_titulos_e_textos_para_destinatario():
    for entrada in (*MOTIVOS.values(), *ERROS.values()):
        assert not re.search(r"\b(revert|bytes32|uint\d*|abi|allowance)\b", entrada.titulo, re.I)
    for codigo in ("RECIPIENT_NOT_APPROVED", "RECIPIENT_JURISDICTION"):
        entrada = MOTIVOS[codigo]
        texto = f"{entrada.titulo} {entrada.explicacao} {entrada.acao_sugerida}".lower()
        assert "receber" in texto
        assert not re.search(r"\b(grupo|país|prazo|validade|vencid\w*|revogad\w*)\b", texto)
