"""CORS do entrypoint de implantação (server.py), lido de CORS_ORIGINS."""

import importlib

import pytest
from fastapi.testclient import TestClient

import server


def _cliente(monkeypatch, origens):
    if origens is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("CORS_ORIGINS", origens)
    return TestClient(importlib.reload(server).app)


@pytest.fixture(autouse=True)
def _restaurar(monkeypatch):
    yield
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    importlib.reload(server)


def _preflight(cliente, origem):
    return cliente.options("/explain", headers={
        "Origin": origem,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })


@pytest.mark.parametrize("origens", [None, "", " , "])
def test_sem_origens_nao_libera_cors(monkeypatch, origens):
    cliente = _cliente(monkeypatch, origens)
    resposta = cliente.get("/health", headers={"Origin": "https://glina.vercel.app"})
    assert resposta.status_code == 200
    assert "access-control-allow-origin" not in resposta.headers
    assert _preflight(cliente, "https://glina.vercel.app").status_code == 400


def test_lista_explicita_libera_apenas_as_origens(monkeypatch):
    cliente = _cliente(monkeypatch, "https://glina.vercel.app, http://localhost:3100")
    for origem in ("https://glina.vercel.app", "http://localhost:3100"):
        preflight = _preflight(cliente, origem)
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == origem
        assert "POST" in preflight.headers["access-control-allow-methods"]
        assert "access-control-allow-credentials" not in preflight.headers
        resposta = cliente.post("/explain", json={"reason": 3}, headers={"Origin": origem})
        assert resposta.status_code == 200
        assert resposta.headers["access-control-allow-origin"] == origem

    for origem in ("https://outra.vercel.app", "https://glina.vercel.app.exemplo.invalid", "null"):
        assert _preflight(cliente, origem).status_code == 400
        resposta = cliente.get("/health", headers={"Origin": origem})
        assert "access-control-allow-origin" not in resposta.headers


def test_origens_canonicas_com_ip_e_porta(monkeypatch):
    cliente = _cliente(monkeypatch, "http://127.0.0.1:3100, http://[::1]:3100, https://localhost")
    for origem in ("http://127.0.0.1:3100", "http://[::1]:3100", "https://localhost"):
        assert _preflight(cliente, origem).headers["access-control-allow-origin"] == origem


@pytest.mark.parametrize("origens", [
    "*",
    "https://*.vercel.app",
    "glina.vercel.app",
    "ftp://glina.vercel.app",
    "https://glina.vercel.app/",
    "https://glina.vercel.app/app",
    "https://glina.vercel.app?x=1",
    "https://glina.vercel.app?",
    "https://glina.vercel.app#",
    "https://glina.vercel.app#fragmento",
    "https://glina.vercel.app:abc",
    "https://glina.vercel.app:65536",
    "https://glina.vercel.app:",
    "https://glina.vercel.app:443",
    "https://glina.vercel.app:03100",
    "https://Glina.vercel.app",
    "https://gli na.vercel.app",
    "https://gli\tna.vercel.app",
    "http://127.1",
    "http://[0:0:0:0:0:0:0:1]:3100",
    "http://[::1",
    "https://usuario@glina.vercel.app",
    "https://glina.vercel.app,*",
])
def test_origens_invalidas_impedem_a_inicializacao(monkeypatch, origens):
    monkeypatch.setenv("CORS_ORIGINS", origens)
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        importlib.reload(server)
