"""glina_econ: nucleo analitico de precos (R04) e simulacao economica (R09) do Glina Nexus.

Modulos:

* :mod:`glina_econ.pricing`    -- SPEC 6.1: custo de compra direta, valor de resgate,
  vantagens de comprador e vendedor, margem incremental da instituicao e memoria de calculo.
* :mod:`glina_econ.discount`   -- SPEC 6.2: valor presente, paridade coberta e separacao de
  desagio temporal, spread comercial e penalidade.
* :mod:`glina_econ.bargaining` -- SPEC 6.3: barganha de Nash ponderada sobre (P, F) em forma
  fechada, com deteccao explicita de inviabilidade e baselines.
* :mod:`glina_econ.matching`   -- SPEC 6.3: casamento comprador/vendedor por programacao linear
  (sugestao off-chain, sujeita a revalidacao on-chain).

Todos os resultados sao condicionais ao modelo sintetico; nenhum dado real e usado.
"""

__version__ = "0.1.0"
