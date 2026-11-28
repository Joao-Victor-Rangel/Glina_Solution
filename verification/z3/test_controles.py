from collections import Counter

import pytest
from z3 import unsat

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
    obrigacoes = {p.nome for p in problemas() if p.esperado == unsat}
    tabela = _passos_por_invariante(obrigacoes, "mercado")
    passos_sem_aceite = {"base", "postOffer", "cancelOffer", "submitProposal0", "submitProposal1",
                         "cancelProposal0", "cancelProposal1", "setFeeBps", "setFeeRecipient",
                         "setAssetListed", "pauseMarket", "unpauseMarket"}
    aceites = {"acceptProposal0", "acceptProposal1"}
    invariantes = {"taxa_nominal", "destinatario_valido", "oferta_tipificada",
                   "propostas_tipificadas", "consumo_unico", "sem_duplo_consumo"}
    for invariante in invariantes:
        assert tabela[invariante] == passos_sem_aceite | aceites, invariante
    assert tabela["mercado_sem_custodia"] == passos_sem_aceite
    for passo in aceites:
        assert f"mercado/{passo}/mercado_sem_custodia" in obrigacoes
        assert f"mercado/{passo}/tentativa/Omega/atomica_em_Omega" in obrigacoes
    for invariante in ("relogio_uint64", "credenciais_tipadas"):
        assert tabela[invariante] == {"base"}
    for token in ("ativo", "brl"):
        for invariante in ("limites_uint", "conservacao", "emissao_liquida", "trava_ativa",
                           "politica_valida", "k_valido", "marca_resgate", "atestado_no_passado"):
            assert tabela[f"{token}_{invariante}"] == {"base"} | aceites

    # Enumera as consultas explícitas da composição documentada.
    ambiente = ("credentialIssue", "credentialRevoke", "permanentlyExclude", "warp")
    movimentos = ("transfer", "transferFrom", "issue", "redeem")
    assert {p.nome for p in CONTROLES if p.esperado == unsat and p.nome.startswith("indutiva/mercado/")} == {
        *(f"indutiva/mercado/{token}_{passo}/mercado_sem_custodia"
          for token in ("ativo", "brl") for passo in movimentos),
        *(f"indutiva/mercado/{passo}/{obrigacao}" for passo in ambiente
          for obrigacao in ("mercado_sem_custodia", "invariantes_de_mercado")),
    }


def test_guardas_dependentes_do_relogio():
    aceite = {"oferta_vigente", "proposta_vigente", "brl_total_destravado"} | {
        f"{perna}_{guarda}" for perna in ("ativo", "brl", "tarifa")
        for guarda in ("origem_prazo", "destino_prazo", "destravado")
    }
    expected = {
        **{(token, passo): {"destino_prazo", "destravado", "origem_prazo"}
           for token in ("cota", "moeda") for passo in ("transfer", "transferFrom")},
        **{(token, "credentialIssue"): {"validade_futura", "validade_maxima"} for token in ("cota", "moeda")},
        **{(token, "warp"): {"monotono"} for token in ("cota", "moeda")},
        ("cota", "issue"): {"destino_prazo", "prazo_cabe"},
        ("moeda", "issue"): {"atestado_vigente", "destino_prazo", "prazo_cabe"},
        ("moeda", "attest"): {"nao_vencida", "sem_fotografia_futura"},
        ("mercado", "postOffer"): {"prazo_futuro", "ttl"},
        ("mercado", "cancelOffer"): {"oferta_vigente"},
        **{("mercado", f"submitProposal{i}"): {"oferta_vigente", "prazo_futuro", "ttl"} for i in range(2)},
        **{("mercado", f"cancelProposal{i}"): {"oferta_vigente", "proposta_vigente"} for i in range(2)},
        **{("mercado", f"acceptProposal{i}"): aceite for i in range(2)},
    }
    assert {passo: set(guardas) for passo, guardas in clock_dependent_guards().items() if guardas} == expected
