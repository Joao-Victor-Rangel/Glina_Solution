from collections import Counter

import pytest

from controles import clock_dependent_guards, problemas_controle
from propriedades import consultar, problemas

CONTROLES = problemas_controle()


@pytest.mark.parametrize("problema", CONTROLES, ids=lambda problema: problema.nome)
def test_resultado_do_controle(problema):
    resultado, detalhe = consultar(problema)
    assert resultado == problema.esperado, detalhe


def test_nomes_unicos():
    nomes = Counter(p.nome for p in (*problemas(), *CONTROLES))
    assert [n for n, k in nomes.items() if k > 1] == []


def test_cada_mutante_tem_par_original():
    mutantes = {p.nome.removeprefix("mutante/") for p in CONTROLES if p.nome.startswith("mutante/")}
    originais = {p.nome.removeprefix("original/") for p in CONTROLES if p.nome.startswith("original/")}
    assert mutantes == originais
    assert {n.split("/")[0] for n in mutantes} == {
        "sem-teto", "sem-carencia", "sem-debito-allowance", "sem-cobertura",
        "replay-oraculo", "sem-validade-maxima", "sem-perna-tarifa",
    }


def _passos_por_invariante(nomes, prefixo):
    """`prefixo/<passo>/Omega/<inv>` -> {inv: {passo}}."""
    tabela = {}
    for nome in nomes:
        partes = nome.split("/")
        if partes[0] == prefixo and len(partes) == 4 and partes[2] == "Omega":
            tabela.setdefault(partes[3], set()).add(partes[1])
    return tabela


@pytest.mark.parametrize("prefixo", ["cota", "moeda"])
def test_estrutura_indutiva_do_ativo_completa(prefixo):
    """Toda invariante tem caso base e passo para todas as transições do ativo."""
    tabela = _passos_por_invariante([p.nome for p in problemas()], prefixo)
    transicoes = {"transfer", "transferFrom", "issue", "redeem", "setPolicy", "pause", "unpause",
                  "approve", "credentialIssue", "credentialRevoke", "permanentlyExclude", "warp"}
    if prefixo == "moeda":
        transicoes |= {"setMinCoverage", "setReserveOracle", "attest", "revokeAttestation"}
    assert set(tabela) >= {"relogio_uint64", "credenciais_tipadas", "limites_uint", "conservacao",
                           "emissao_liquida", "trava_ativa", "politica_valida", "k_valido",
                           "marca_resgate", "atestado_no_passado"}
    for invariante, passos in tabela.items():
        assert "base" in passos, invariante
        assert passos - {"base"} == transicoes, invariante


def test_estrutura_indutiva_do_mercado_completa():
    tabela = _passos_por_invariante([p.nome for p in problemas()], "mercado")
    for invariante in ("taxa_nominal", "destinatario_valido", "oferta_tipificada",
                       "propostas_tipificadas", "consumo_unico", "sem_duplo_consumo"):
        passos = tabela[invariante]
        assert {"base", "postOffer", "cancelOffer", "submitProposal0", "submitProposal1",
                "cancelProposal0", "cancelProposal1", "setFeeBps", "setFeeRecipient",
                "setAssetListed", "pauseMarket", "unpauseMarket",
                "acceptProposal0", "acceptProposal1"} <= passos, invariante
    # A composição com passos de ativo e de ambiente fica em controles.py.
    nomes = {p.nome for p in CONTROLES}
    for passo in ("credentialIssue", "credentialRevoke", "permanentlyExclude", "warp"):
        assert f"indutiva/mercado/{passo}/mercado_sem_custodia" in nomes
    for token in ("ativo", "brl"):
        for passo in ("transfer", "transferFrom", "issue", "redeem"):
            assert f"indutiva/mercado/{token}_{passo}/mercado_sem_custodia" in nomes


def test_guardas_dependentes_do_relogio():
    guardas = clock_dependent_guards()
    assert guardas[("cota", "transfer")] == ["destino_prazo", "destravado", "origem_prazo"]
    assert guardas[("cota", "redeem")] == []
    assert guardas[("moeda", "issue")] == ["atestado_vigente", "destino_prazo", "prazo_cabe"]
    assert guardas[("moeda", "attest")] == ["nao_vencida", "sem_fotografia_futura"]
    assert guardas[("cota", "credentialIssue")] == ["validade_futura", "validade_maxima"]
    assert guardas[("cota", "warp")] == ["monotono"]
    assert guardas[("mercado", "postOffer")] == ["prazo_futuro", "ttl"]
    assert {"oferta_vigente", "proposta_vigente", "brl_total_destravado"} <= set(
        guardas[("mercado", "acceptProposal0")])
    for (modelo, passo), nomes in guardas.items():
        if passo in ("setPolicy", "pause", "unpause", "approve", "setMinCoverage",
                     "setReserveOracle", "revokeAttestation", "setFeeBps", "setFeeRecipient",
                     "setAssetListed", "pauseMarket", "unpauseMarket"):
            assert nomes == [], (modelo, passo)
