# Viabilidade econômica do P2P: ponto de equilíbrio com LTV e CAC

> **Todos os valores são sintéticos.** Saem do Digital Twin v2 (64 sementes de avaliação, 4001–4064) e de cenários declarados abaixo. Nenhum número vem de clientes, de uma instituição ou de mercado real. As conclusões são condicionais aos cenários.

O [Twin v2](twin-v2-pareto.md) mostrou que, por ciclo, o P2P com a tarifa do contrato tem margem menor que a política A (só primário), mesmo no teto de 200 bps. Esta análise pergunta quantos clientes novos o P2P precisa trazer, e com qual valor de vida (LTV) e custo de aquisição (CAC), para cobrir essa diferença. A análise reaproveita as saídas do v2 sem rodar sementes novas, e a reprodução do v2 foi conferida byte a byte.

## Formulação

Por ciclo e por trajetória, para uma política P com P2P comparada com A:

```
ΔΠ = R_P2P − C_P2P − M_perdida + N · (LTV − CAC)
```

| Termo | Definição operacional no Twin |
|---|---|
| `R_P2P` | receita de tarifa P2P (regra do contrato, `ceil`, teto efetivo de 2%) |
| `C_P2P` | variação de custos variáveis frente a A, líquida dos custos primários evitados; negativa quando há economia |
| `M_perdida` | queda da receita primária frente a A menos `(1 − α)` · margem deslocada; α é a fração da margem deslocada que seria da instituição sem P2P |
| `N` | clientes novos atendidos por ciclo |
| `LTV` | `c · Σ_{k=1..H} (ρ/(1+d))^k`, contribuição `c` por ciclo mantido, retenção ρ, desconto d, H = 12; começa no ciclo 1 para não contar o ciclo corrente duas vezes |

A identidade `R_P2P − C_P2P − M_perdida = Π_P − Π_A (com α)` é conferida semente a semente. O código aborta se ela falhar, e o teste `test_decomposicao_bate_com_breakeven_v2` a compara com o `breakeven.csv` do v2.

Com déficit `D = M_perdida + C_P2P − R_P2P`:

```
N_min = 0                               se D ≤ 0
N_min = ceil(D / (LTV − CAC))           se D > 0 e LTV > CAC
N_min = inatingível                     se D > 0 e LTV ≤ CAC
```

No último caso, cada cliente adquirido aumenta a perda, e nenhum volume de aquisição fecha o déficit.

## Decomposição (α = 1, média por ciclo, IC 95%)

| Política | R_P2P | C_P2P | M_perdida | Déficit D | Novos atendidos |
|---|---:|---:|---:|---:|---:|
| T000 (0 bps) | 0,00 | −147,20 | 2.645,11 | 2.497,92 [2.409,14; 2.586,69] | 39,42 |
| T100 (100 bps) | 251,09 | −149,19 | 2.648,29 | 2.248,01 [2.169,02; 2.327,01] | 37,14 |
| T200 (200 bps) | 494,11 | −151,25 | 2.648,91 | 2.003,55 [1.931,57; 2.075,53] | 34,55 |

A tarifa recupera cerca de 19% da margem primária deslocada no teto. O P2P economiza custo variável (C negativo), mas o termo dominante é `M_perdida`: clientes que pagariam spread primário passam a negociar entre si. Em T200, Π = R$ 923,35 por ciclo. O P2P continua lucrativo em termos absolutos, mas fica abaixo de A (R$ 2.926,90). [`decomposicao.csv`](../economics/twin/out/viabilidade/decomposicao.csv)

## Cenários

Os três cenários são hipóteses declaradas, não estimativas.

- **Valores de `c`:** reproduzem os níveis V1, V2 e V4 da análise de retenção do v2.
- **CAC:** está posto em relação à margem média de R$ 14,79 por perna atendida no Twin.
- **α < 1:** só no otimista, que supõe que um quarto da margem deslocada iria para concorrentes de qualquer forma.

| Cenário | c (R$/ciclo) | ρ | CAC | α | LTV | LTV − CAC |
|---|---:|---:|---:|---:|---:|---:|
| Conservador | 5 | 0,50 | 25 | 1,00 | 4,81 | −20,19 |
| Central | 15 | 0,70 | 10 | 1,00 | 32,45 | 22,45 |
| Otimista | 30 | 0,85 | 5 | 0,75 | 133,18 | 128,18 |

Resultado para a política central, T200 (`ceil`, IC 95% do déficit propagado para N_min):

| Cenário | Déficit | N_min [IC] | Atendidos no modelo | ΔΠ econômico com os atendidos [IC] | Situação |
|---|---:|---:|---:|---:|---|
| Conservador | 2.003,55 | inatingível | 34,55 | −2.701,16 [−2.781,61; −2.620,71] | insustentável: LTV ≤ CAC |
| Central | 2.003,55 | 90 [87; 93] | 34,55 | −1.227,82 [−1.303,93; −1.151,71] | exige 55 clientes além dos atendidos |
| Otimista | 1.384,60 | 11 [11; 12] | 34,55 | +3.043,49 [+2.852,38; +3.234,60] | sustentável com os atendidos |

No cenário central, T000 exige 112 [108; 116] clientes e T100 exige 101 [97; 104]. Tarifa maior reduz o déficit mais do que reduz os atendidos. [`cenarios.csv`](../economics/twin/out/viabilidade/cenarios.csv)

![Clientes necessários por cenário](../economics/twin/out/viabilidade/graficos/equilibrio_clientes.svg)

## Grade LTV × CAC e região inviável

Com o déficit de T200 (α = 1) e os 34,55 atendidos que o modelo já produz, o P2P se paga quando `LTV − CAC ≥ 2.003,55 / 34,55 = R$ 58,00`. O valor coincide com o break-even por atendido do v2. Exemplos da grade:

| LTV | CAC = 0 | CAC = 5 | CAC = 10 | CAC = 25 |
|---:|---|---|---|---|
| 20 | 101 (faltam 66) | 134 | 201 | inatingível |
| 40 | 51 (faltam 16) | 58 | 67 | 134 |
| 60 | 34, sustentável | 37 (faltam 2) | 41 | 58 |
| 100 | 21, sustentável | 22 | 23 | 27 |

Toda célula com LTV ≤ CAC é inviável. O cenário central (LTV 32,45) fica longe da fronteira: precisaria de LTV ≥ 68 com CAC 10. [`grade_ltv_cac.csv`](../economics/twin/out/viabilidade/grade_ltv_cac.csv)

![Grade LTV × CAC](../economics/twin/out/viabilidade/graficos/grade_ltv_cac.svg)

## Sensibilidade: o que mais move o resultado

O tornado combina duas fontes:

- **Variação analítica** de c, ρ, d, CAC e α sobre as mesmas 64 sementes.
- **Grade de sensibilidade do v2** a 200 bps (32 sementes por variação), para os parâmetros de mercado.

A métrica é o ΔΠ econômico do cenário central, cuja base é −1.227,82.

| Parâmetro | Faixa | ΔΠ baixo → alto | Amplitude |
|---|---|---|---:|
| penalidade de execução | 0 → 0,1 | −191 → −2.373 | 2.182 |
| contribuição c | 5 → 30 | −1.975 → −107 | 1.869 |
| retenção ρ | 0,50 → 0,85 | −1.851 → −49 | 1.802 |
| chegada de vendas | 2,5 → 7,5 | −302 → −1.881 | 1.579 |
| taxa de chegada | 0,5 → 1,5 | −534 → −2.048 | 1.514 |
| contrafactual α | 0,5 → 1,0 | +10 → −1.228 | 1.238 |
| elasticidade | 0 → 48 | −1.976 → −880 | 1.096 |
| CAC | 0 → 25 | −882 → −1.746 | 864 |

Os demais parâmetros têm amplitude abaixo de 530: spread de venda, custo primário, spread de compra, desconto, custo P2P, volatilidade e peso do vendedor. Nenhuma variação isolada torna o cenário central positivo, exceto α = 0,5, que chega a +10, praticamente o empate. [`tornado.csv`](../economics/twin/out/viabilidade/tornado.csv)

![Tornado](../economics/twin/out/viabilidade/graficos/tornado.svg)

## Conformidade com o teto de 2%

Para cada política e semente, a análise calcula a tarifa efetiva máxima entre as execuções simuladas.

- **Políticas do contrato:** T000–T200 ficam em ≤ 0,0200. Em T199 e T200, o arredondamento `ceil` leva o máximo exatamente a 0,0200, e o contrato bloqueia as execuções que passariam disso (5 pares em T200 nas 64 sementes).
- **Políticas fora do contrato:** B_r09 e C_hist seguem a regra do R09 e não são executáveis no contrato. Ficam marcadas como hipotéticas e fora das conclusões.

[`conformidade_tarifa.csv`](../economics/twin/out/viabilidade/conformidade_tarifa.csv)

## Pareto com aquisição

No cenário central, a análise soma `N_atendidos · (LTV − CAC)` ao lucro de cada política executável. A e todas as políticas do contrato continuam não dominadas, porque trocam lucro por volume P2P e utilidade do usuário. Nenhuma política executável alcança a margem de A: a melhor, T200, fica R$ 1.227,82 abaixo, e a utilidade do usuário sobe de 4.100 para 6.833. A região inviável desse plano é a de lucro acima de A com volume P2P positivo. [`pareto_cac.csv`](../economics/twin/out/viabilidade/pareto_cac.csv)

## Conclusão de negócio

Sob as hipóteses do Twin, a tarifa sozinha não paga o P2P. No teto de 200 bps, ela recupera R$ 494 dos R$ 2.649 de margem primária deslocada por ciclo. A viabilidade depende de aquisição e retenção:

- **Conservador:** com LTV abaixo do CAC, o P2P é insustentável em qualquer volume.
- **Central:** exige cerca de 90 clientes novos atendidos por ciclo, 2,6 vezes os 34,55 que o modelo produz. Alternativamente, exige LTV − CAC ≥ R$ 58, contra R$ 22,45 no cenário. Esse é o caso que um piloto teria de refutar.
- **Otimista:** fecha com folga, mas depende de duas hipóteses fortes ao mesmo tempo: retenção de 85% com R$ 30 por ciclo, e um quarto da margem deslocada que se perderia de qualquer forma.

O que mais move o resultado são a penalidade de execução e a dinâmica de chegada, parâmetros de mercado, junto com c e ρ, parâmetros de cliente. Medir esses quatro em dados reais vale mais que refinar o modelo. Enquanto não houver essa medição, o P2P deve ser apresentado como alavanca de aquisição e retenção, com custo de margem conhecido, e não como fonte de receita.

## Limitações

- **Fonte dos dados:** todos os parâmetros e cenários são sintéticos. LTV, CAC, ρ e α não foram estimados com dados.
- **Combinação das fontes:** o tornado mistura variação analítica (64 sementes) com a grade do v2 (32 sementes). As amplitudes são comparáveis em ordem de grandeza, não em precisão.
- **Clientes novos:** N é tratado como exógeno. O Twin não modela como a aquisição muda a fila, os spreads ou a canibalização.
- **Horizonte:** H = 12 ciclos, sem custo de capital além do desconto d, sem impostos e sem custos fixos de operação.
- **Monte Carlo:** não houve Monte Carlo conjunto dos parâmetros, apenas variação de um parâmetro por vez. Os intervalos são de média entre sementes (t de Student), não de incerteza de parâmetro.

## Reprodução

Na pasta `economics/`, com o ambiente do projeto:

```
python -m glina_econ.twin.viabilidade --config twin/config_viabilidade.json --out twin/out/viabilidade
python -m pytest -q tests/test_viabilidade.py
```

O comando lê `twin/out/v2` (versionado) e grava CSVs, `config.json` e os três SVGs. O teste `test_saidas_reprodutiveis` regenera tudo numa pasta temporária e compara com os arquivos publicados.

| Arquivo | Conteúdo |
|---|---|
| [`config_viabilidade.json`](../economics/twin/config_viabilidade.json) | cenários, justificativas, grades e faixas do tornado |
| [`viabilidade.py`](../economics/glina_econ/twin/viabilidade.py) | cálculo, tabelas e gráficos |
| [`test_viabilidade.py`](../economics/tests/test_viabilidade.py) | 6 testes: casos de N_min, LTV, identidade da decomposição, α, reprodutibilidade e teto de 2% |
| [`out/viabilidade/`](../economics/twin/out/viabilidade/) | `decomposicao`, `cenarios`, `grade_ltv_cac`, `tornado`, `conformidade_tarifa`, `pareto_cac` e gráficos |

A revisão adversarial independente desta análise (Codex ou outro revisor) **não foi feita** e fica pendente.
