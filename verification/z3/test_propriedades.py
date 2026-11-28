import pytest

from propriedades import consultar, problemas


@pytest.mark.parametrize(
    "problema", problemas(), ids=lambda problema: problema.nome
)
def test_resultado_do_solver(problema):
    resultado, detalhe = consultar(problema)
    assert resultado == problema.esperado, detalhe
