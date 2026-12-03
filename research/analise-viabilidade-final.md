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
| `N` | clientes novos atendidos por ciclo; o CAC incide por cliente atendido |
| `LTV` | `c · Σ_{k=1..H} (ρ/(1+d))^k`, contribuição `c` por ciclo mantido, retenção ρ, desconto d, H = 12; começa no ciclo 1 para não contar o ciclo corrente duas vezes |

A identidade `R_P2P − C_P2P − M_perdida = Π_P − Π_A` é conferida semente a semente com α = 1. O código aborta se ela falhar. Com α < 1, o termo de α entra dos dois lados e a identidade não confere nada além da conta. Por isso o teste `test_decomposicao_reproduz_a_margem_da_v2` compara a média com o `breakeven.csv` do v2 (α = 1) e com o `contrafactual.csv` do v2 (α = 0,75 e 0,5, calculado em outro código).

**Duas escolhas de modelagem mudam o número de clientes.** Os 34,55 atendidos novos de T200 vêm da elasticidade do Twin, não de aquisição paga (a política A não tem clientes novos). A variante principal cobra CAC também deles, como se a instituição pagasse para atraí-los. E cobra o CAC só de quem é atendido: em T200 o modelo admite 44,83 clientes novos por ciclo, e 10,28 (23%) saem sem atendimento. As tabelas de cenários trazem as duas alternativas:

- **orgânicos sem CAC:** os N_at do modelo contribuem LTV sem CAC, e só os clientes pagos além deles pagam CAC;
- **CAC por admitido:** `N_at · LTV − N_adm · CAC`, cobrando também quem sai sem atendimento.

Com déficit `D = M_perdida + C_P2P − R_P2P`:

```
N_min = 0                               se D ≤ 0
N_min = ceil(D / (LTV − CAC))           se D > 0 e LTV > CAC
N_min = inatingível                     se D > 0 e LTV ≤ CAC
```

No último caso, cada cliente pago adicional aumenta a perda, e nenhum volume de aquisição fecha o déficit.

A situação ("sustentável" ou "exige X clientes além") é decidida pelo sinal de `−D + N_at · (LTV − CAC)`, com N_at fracionário, e X = `ceil((D − N_at · (LTV − CAC)) / (LTV − CAC))`.

## Decomposição (α = 1, média por ciclo, IC 95%)

| Política | R_P2P | C_P2P | M_perdida | Déficit D | Novos atendidos |
|---|---:|---:|---:|---:|---:|
| T000 (0 bps) | 0,00 | −147,20 | 2.645,11 | 2.497,92 [2.409,14; 2.586,69] | 39,42 |
| T100 (100 bps) | 251,09 | −149,19 | 2.648,29 | 2.248,01 [2.169,02; 2.327,01] | 37,14 |
| T200 (200 bps) | 494,11 | −151,25 | 2.648,91 | 2.003,55 [1.931,57; 2.075,53] | 34,55 |

No teto, a tarifa recupera cerca de 19% da queda de receita primária (R$ 494 de R$ 2.649), ou 20% da margem líquida dos pedidos deslocados (R$ 2.475,78, a grandeza que o contrafactual α usa). O P2P economiza custo variável (C negativo), mas o termo dominante é `M_perdida`: clientes que pagariam spread primário passam a negociar entre si. Em T200, Π = R$ 923,35 por ciclo. O P2P continua lucrativo em termos absolutos, mas fica abaixo de A (R$ 2.926,90). [`decomposicao.csv`](../economics/twin/out/viabilidade/decomposicao.csv)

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

As alternativas de CAC, para T200 [IC 95%]:

| Cenário | Principal | Orgânicos sem CAC | Clientes pagos além dos orgânicos | CAC por admitido (44,83) |
|---|---:|---:|---:|---:|
| Conservador | −2.701,16 | −1.837,49 [−1.909,11; −1.765,86] | insustentável: LTV ≤ CAC | −2.958,19 [−3.037,17; −2.879,21] |
| Central | −1.227,82 | −882,35 [−964,57; −800,13] | 40 | −1.330,63 [−1.405,17; −1.256,08] |
| Otimista | +3.043,49 | +3.216,23 [+3.018,07; +3.414,38] | 0 | +2.992,09 [+2.801,32; +3.182,85] |

Nenhum veredito muda. O número de clientes além do modelo no cenário central muda: 55 na variante principal, 40 se os orgânicos não pagam CAC, e cerca de 82 admitidos (63 atendidos) se o CAC incide sobre os admitidos. No conservador, os orgânicos ainda adicionam valor; só os clientes pagos aumentam a perda.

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

Os demais parâmetros têm amplitude abaixo de 530: spread de venda, custo primário, spread de compra, desconto, custo P2P, volatilidade e peso do vendedor. Nenhuma variação isolada torna o cenário central positivo, exceto α = 0,5, que chega a +10,07 [−36,5; +56,7], praticamente o empate. A ordem do tornado depende das faixas escolhidas: c varia 6 vezes, a penalidade vai de 0 a 10%, e α só de 0,5 a 1, de um lado. As linhas do v2 usam as 32 sementes 4001–4032, com base −1.218,80 em vez de −1.227,82; a diferença de R$ 9 é pequena diante das amplitudes. [`tornado.csv`](../economics/twin/out/viabilidade/tornado.csv)

![Tornado](../economics/twin/out/viabilidade/graficos/tornado.svg)

## Conformidade com o teto de 2%

Para cada política e semente, a análise calcula a tarifa efetiva máxima entre as execuções simuladas.

- **Políticas do contrato:** T000–T200 ficam em ≤ 0,0200. Em T199 e T200, o arredondamento `ceil` leva o máximo exatamente a 0,0200.
- **Bloqueios:** o contrato bloqueia ocorrências par-período pela malha por lote, pelo teto efetivo (inclusive a tarifa mínima de 1 centavo) e pelos limites de `uint128`. Na avaliação são 32 ocorrências, 5 delas em T200, e as outras 27 se espalham de 40 a 199 bps. Não são um efeito só do teto de 2%.
- **Políticas fora do contrato:** B_r09 e C_hist seguem a regra do R09, não a do contrato. Em B_r09 a coluna `executavel_no_contrato` fica vazia (cabe no teto, mas base e arredondamento diferem). As duas ficam marcadas como hipotéticas e fora das conclusões.

[`conformidade_tarifa.csv`](../economics/twin/out/viabilidade/conformidade_tarifa.csv)

## Pareto com aquisição

No cenário central, a análise soma `N_atendidos · (LTV − CAC)` ao lucro de cada política executável. A e todas as políticas do contrato continuam não dominadas em (lucro com aquisição, utilidade, volume P2P). Isso decorre da troca entre lucro e utilidade: de T000 a T200, o lucro sobe e a utilidade cai, estritamente. O volume P2P não é monótono: só em (lucro, volume), T005 seria dominada por T010, e T040 por T050. Nenhuma política executável alcança a margem de A no cenário central: a melhor, T200, fica R$ 1.227,82 abaixo, e a utilidade do usuário sobe de 4.100 para 6.833. Na grade simulada e no cenário central, nenhum ponto tem lucro acima de A com volume P2P positivo. No otimista, T200 fica cerca de R$ 3.043 acima de A. [`pareto_cac.csv`](../economics/twin/out/viabilidade/pareto_cac.csv)

## Conclusão de negócio

Sob as hipóteses do Twin, a tarifa sozinha não paga o P2P. No teto de 200 bps, ela recupera R$ 494 dos R$ 2.649 de queda da receita primária por ciclo. A viabilidade depende de aquisição e retenção:

- **Conservador:** com LTV abaixo do CAC, o P2P é insustentável em qualquer volume.
- **Central:** exige cerca de 90 clientes novos atendidos por ciclo, 2,6 vezes os 34,55 que o modelo produz, se todos pagam CAC. Se os clientes que o modelo atrai não pagam CAC, faltam 40 clientes pagos; se o CAC incide sobre os admitidos, faltam cerca de 82. Alternativamente, exige LTV − CAC ≥ R$ 58, contra R$ 22,45 no cenário. Esse é o caso que um piloto teria de refutar.
- **Otimista:** fecha com folga e não depende de α. Com α = 1 e CAC 5, basta LTV − CAC ≥ 58, e c = 30 (com ρ = 0,70) ou ρ = 0,85 (com c = 15) já chegam lá sozinhos: ganhos de +66 e +124 por ciclo. Com os dois juntos, o ganho é +2.425. A hipótese forte é o CAC de R$ 5 combinado com contribuição ou retenção alta.

Nas faixas escolhidas, o que mais move o resultado são a penalidade de execução e a dinâmica de chegada, parâmetros de mercado, junto com c e ρ, parâmetros de cliente. O contrafactual α (quanto da margem deslocada ficaria com a instituição sem P2P) é o único que, sozinho, leva o cenário central ao empate. Medir esses cinco em dados reais vale mais que refinar o modelo, e o CAC tem de ser medido por cliente admitido. Enquanto não houver essa medição, o P2P deve ser apresentado como alavanca de aquisição e retenção, com custo de margem conhecido, e não como fonte de receita.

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
| [`test_viabilidade.py`](../economics/tests/test_viabilidade.py) | 7 testes: casos de N_min, situação (inclusive o empate fracionário), LTV, decomposição contra `breakeven.csv` e `contrafactual.csv` do v2 (α = 1; 0,75; 0,5), variantes de CAC, reprodutibilidade e teto de 2% |
| [`out/viabilidade/`](../economics/twin/out/viabilidade/) | `decomposicao`, `cenarios`, `grade_ltv_cac`, `tornado`, `conformidade_tarifa`, `pareto_cac` e gráficos |

## Revisão independente

Em 2026-12-03, um revisor independente (agente separado) recalculou os números a partir do `bruto.csv` da v2 com script próprio, sem importar `viabilidade.py`. Tudo se reproduziu: decomposição, LTVs, N_min, ICs, grade, tornado, conformidade e Pareto. A regeneração deu arquivos idênticos aos publicados, e a v2 rodada de novo saiu byte a byte igual. Não houve erro aritmético. Os problemas eram de interpretação e de código latente, conferidos e corrigidos nesta versão:

- a conclusão do otimista dizia depender de α e de c e ρ juntos; não depende de nenhum dos dois;
- duas escolhas de CAC não estavam declaradas (CAC sobre os clientes que o modelo atrai e CAC por atendido); agora estão na Formulação, com as variantes nas tabelas;
- a conclusão sobre o tornado omitia α, a única variação que leva o central ao empate, e não dizia que a ordem depende das faixas;
- "margem primária deslocada" nomeava a queda de receita primária;
- os bloqueios do contrato eram atribuídos só ao teto de 2% e contados como pares;
- a não dominância do Pareto era atribuída ao volume P2P, quando vem da troca lucro × utilidade;
- `situacao` decidia pelo `ceil` de N_min e podia imprimir "exige 0 clientes além" (não ocorria na grade publicada; a correção mudou em 1 o texto de onze células da grade com LTV − CAC de 5, 15 ou 30, para o valor correto com N_at fracionário);
- o rótulo do tornado arredondava 0,025 para 0,03;
- o teste de α só repetia a fórmula; agora compara com o `contrafactual.csv` da v2.

Não houve revisão por Codex nem por pessoa.
