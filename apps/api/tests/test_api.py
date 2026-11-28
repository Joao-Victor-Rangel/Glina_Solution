import pytest
from fastapi.testclient import TestClient

from glina_api.explicacoes import ERROS, MOTIVOS
from glina_api.main import app
from test_explicacoes import retorno


client = TestClient(app)


def test_health_e_catalogo():
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
    resposta = client.get("/policies/catalogo")
    assert resposta.status_code == 200
    catalogo = resposta.json()
    for nome, esperado in (("motivos", MOTIVOS), ("erros", ERROS)):
        assert [item["codigo"] for item in catalogo[nome]] == list(esperado)
        for item in catalogo[nome]:
            assert set(item) == {"codigo", "titulo", "explicacao", "acao_sugerida", "quem_resolve", "severidade"}
            assert item["quem_resolve"] in {"investidor", "gestor", "emissor", "custodiante", "sistema"}


def test_reason_por_nome_ou_indice_e_erro_por_nome():
    nome = client.post("/explain", json={"reason": "RECIPIENT_NOT_APPROVED"})
    indice = client.post("/explain", json={"reason": 3})
    assert nome.status_code == indice.status_code == 200
    assert nome.json() == indice.json()
    assert "destinatário" in nome.json()["explicacao"]
    erro = client.post("/explain", json={"error": "ReserveNotConfigured"})
    assert erro.status_code == 200
    assert erro.json()["quem_resolve"] == "gestor"


@pytest.mark.parametrize(
    "seletor,codigo,palavras,outras_palavras,segredos",
    [
        ("46c62cd3", "WalletNotApproved", ("ab" * 20,), ("cd" * 20,), ("ab" * 20, "wallet")),
        ("7f95bd68", "JurisdictionDenied", ("ab" * 20,), ("cd" * 20,), ("ab" * 20, "wallet")),
        ("f82fc6b7", "ConcentrationExceeded", (12345678, 87654321), (9, 10),
         ("12345678", "87654321", "balanceAfter", "cap")),
        ("cf479181", "InsufficientBalance", (12345678, 87654321), (9, 10),
         ("12345678", "87654321", "balance", "requested")),
        ("8a215504", "LockupActive", (12345678, 87654321), (9, 10),
         ("12345678", "87654321", "unlocked", "requested")),
        ("c6759bd9", "PriceBelowAsk", (12345678, 87654321), (9, 10),
         ("12345678", "87654321", "askPrice")),
        ("778cfe40", "OfferTermsMismatch", ("ae" * 32, "ff" * 32), ("ab" * 32, "cd" * 32),
         ("ae" * 32, "ff" * 32, "expected", "provided")),
        ("813f52be", "SettlementBlocked", (1, 3), (2, 8),
         ("leg", "reason", "RECIPIENT_NOT_APPROVED", "INSUFFICIENT_BALANCE")),
    ],
)
def test_explicacoes_de_operacao_sem_campos_da_contraparte(seletor, codigo, palavras, outras_palavras, segredos):
    dados = retorno(seletor, *palavras)
    resposta = client.post("/explain", json={"revert_data": dados})
    outra = client.post("/explain", json={"revert_data": retorno(seletor, *outras_palavras)})
    por_nome = client.post("/explain", json={"error": codigo})
    assert resposta.status_code == outra.status_code == por_nome.status_code == 200
    assert resposta.json() == outra.json() == por_nome.json()
    assert dados not in resposta.text
    assert all(segredo not in resposta.text for segredo in segredos)


@pytest.mark.parametrize(
    "entrada,codigo",
    [
        ({}, "ENTRADA_INVALIDA"),
        ({"reason": 0, "error": "TokenPaused"}, "ENTRADA_INVALIDA"),
        ({"reason": True}, "ENTRADA_INVALIDA"),
        ({"reason": "99"}, "MOTIVO_DESCONHECIDO"),
        ({"reason": -1}, "MOTIVO_DESCONHECIDO"),
        ({"reason": 99}, "MOTIVO_DESCONHECIDO"),
        ({"error": "Dado da contraparte"}, "ERRO_DESCONHECIDO"),
        ({"revert_data": "0xdeadbeef"}, "ERRO_DESCONHECIDO"),
        ({"revert_data": "0xzxy"}, "DADOS_INVALIDOS"),
        ({"revert_data": "0x" + "ab" * 101}, "ENTRADA_INVALIDA"),
        ({"reason": 3, "Dado da contraparte": "Dado da contraparte"}, "ENTRADA_INVALIDA"),
    ],
)
def test_explain_invalido_sem_eco(entrada, codigo):
    resposta = client.post("/explain", json=entrada)
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codigo"] == codigo
    assert resposta.json()["detail"]["mensagem"]
    assert "Dado da contraparte" not in resposta.text


EXEMPLO = dict(Q=100, x=6, preco_compra="6.20", preco_recompra="5.80", delta="0.05", P="5.85", F="5.85")


def test_quote_exemplo_spec_6_1():
    resposta = client.post("/quote", json={"exemplo": True})
    direta = client.post("/quote", json=EXEMPLO)
    assert resposta.status_code == direta.status_code == 200
    assert resposta.json() == direta.json()
    memoria = resposta.json()
    assert memoria["resultados"] == {
        "B": "620.00", "V": "551.00", "QP": "585.00", "F": "5.85",
        "recebido_vendedor": "585.00", "pago_comprador": "590.85", "u_b": "29.15", "u_v": "34.00",
        "receita_bruta_instituicao": "5.85", "soma_vantagens": "69.00", "margem_incremental": None,
        "B*": "620.00", "V*": "551.00", "g_b": "29.15", "g_v": "34.00", "excedente_total": None,
    }
    assert any("não é lucro" in aviso for aviso in memoria["avisos"])
    assert all({"formula", "valor", "descricao"} <= linha.keys() for linha in memoria["linhas"])


def test_quote_spreads_e_contrafactual():
    resposta = client.post("/quote", json={
        "Q": 10, "x": 5, "s_b": 0.04, "s_v": 0.02, "delta": 0.05, "P": 5, "F": 1,
        "custos_variaveis": "0.50", "margem_primaria_perdida": "-2", "receita_novos_clientes": 0,
        "reserva_vendedor": 48, "moeda": "USD",
    })
    assert resposta.status_code == 200
    memoria = resposta.json()
    assert memoria["resultados"]["B"] == "52.00"
    assert memoria["resultados"]["V"] == "46.55"
    assert memoria["resultados"]["margem_incremental"] == "2.50"
    assert memoria["resultados"]["g_v"] == "2.00"
    assert "USD" in memoria["linhas"][0]["descricao"]


@pytest.mark.parametrize(
    "entrada",
    [
        {}, {"exemplo": "true"}, {"exemplo": True, "Q": 12}, {"Q": 8},
        EXEMPLO | {"Q": 0}, EXEMPLO | {"Q": True}, EXEMPLO | {"P": "NaN"},
        EXEMPLO | {"x": "1e1000000"}, EXEMPLO | {"F": "-0.01"}, EXEMPLO | {"delta": 1},
        EXEMPLO | {"moeda": "dado"}, EXEMPLO | {"preco_compra": "5.90"},
        EXEMPLO | {"preco_recompra": "6.10"}, EXEMPLO | {"s_b": 0},
        EXEMPLO | {"preco_recompra": None}, EXEMPLO | {"custos_variaveis": "-0.001"},
    ],
)
def test_quote_invalido(entrada):
    resposta = client.post("/quote", json=entrada)
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["codigo"] == "ENTRADA_INVALIDA"
    assert resposta.json()["detail"]["mensagem"]


def test_json_malformado():
    resposta = client.post("/explain", content="{", headers={"Content-Type": "application/json"})
    assert resposta.status_code == 422
    assert resposta.json()["detail"]["mensagem"] == "Envie um JSON válido."
