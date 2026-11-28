# Digital Twin v2: tarifa fiel ao contrato e estudo multiobjetivo

**Dados 100% sintéticos.** Nenhum número deste documento vem da Glina, de clientes ou de
mercado real. O valor futuro de clientes (V) é **hipotético** e entra só como cenário. Os
resultados valem para o modelo e os parâmetros declarados em
[`config_v2.json`](../economics/twin/config_v2.json).

Este estudo **estende** o R09 sem alterá-lo. A configuração, os CSVs e o
[relatório original](twin-resultados.md) continuam como estavam; rodar o comando original
depois desta mudança reproduz os seis arquivos de `twin/out/default/` byte a byte.

## Resumo

- Cada liquidação P2P na regra do `SecondaryMarket` confere os limites `uint128` de quantidade,
  preço e bruto, a malha de preço inteiro em centavos por unidade e o teto efetivo de 2%.
- **D** (tarifa que maximiza a margem na calibração, grade de 0 a 200 bps) escolheu **200 bps**,
  o próprio teto. Na avaliação (n = 64), D ainda perde **R$ 2.003,55** de margem por
  trajetória frente a A (IC 95% de R$ 1.931,57 a R$ 2.075,53) e entrega **R$ 2.732,24** a mais
  de utilidade aos usuários (IC de R$ 2.652,63 a R$ 2.811,85). Todas as tarifas testadas na
  grade ficam abaixo da margem de A.
- O **C histórico** (12%) não é executável: `setFeeBps(1200)` reverte com `FeeTooHigh`. Ele
  fica nas tabelas só como contrafactual histórico.
- **E** (Pareto e epsilon-restrição): sem valor futuro (V0) e com o cenário conservador (V1),
  nenhuma política da grade atinge nem 50% da margem de A com volume P2P mínimo. A região
  viável só aparece com V hipotético moderado ou maior (V2 a V4).
- **Break-even**: para igualar a margem de A, cada novo cliente **efetivamente atendido** em D
  precisaria valer **R$ 58,00** em valor presente futuro (IC bootstrap de R$ 54,97 a
  R$ 61,06); por novo **admitido**, **R$ 44,69** (R$ 42,28 a R$ 47,07). Com retenção de 70% por
  ciclo, isso exige cerca de R$ 26,80 de contribuição líquida por ciclo mantido.

## O que muda em relação ao R09

| Cenário | R09 | v2 |
|---|---|---|
| A | Primário | Igual (mesmo motor, sementes novas) |
| B | 1% do nocional de referência, arredondado ao centavo (meio-par) | 100 bps sobre o bruto, `ceil`, regra do contrato. A regra R09 aparece como `B_r09` para comparação |
| C | Grade até 12%, escolheu 12% | Mantido como `C_hist`, rotulado **não executável** |
| D | — | Grade de 24 tarifas entre 0 e 200 bps na regra do contrato, seleção pela margem média de calibração |
| E | — | Pareto e epsilon-restrição sobre (Π + V, U, Q), com cinco cenários de V |
| F | — | Não executado (ver seção própria) |

A grade é 0, 5, 10, 20, 30, …, 190, 195, 199 e 200 bps. Os pontos 195 e 199 testam o
comportamento perto do teto, onde o arredondamento para cima pode fazer a tarifa efetiva passar
de 2%.

## Regra de tarifa do contrato

Fonte: [`contracts/src/SecondaryMarket.sol`](../contracts/src/SecondaryMarket.sol), lida sem
alteração. Implementação: [`tarifa_contrato.py`](../economics/glina_econ/twin/tarifa_contrato.py).

- `gross = ceil(quantity · price / 10^decimals)`, com `quantity` em unidades mínimas do ativo
  e `price` em centavos de BRL por unidade inteira. O mercado exige tokens com duas casas.
  Para um lote de `q` EUR inteiros, `quantity = 100 · q` e `gross = q · price`, em passos de
  `q` centavos. Quantidade, preço e bruto têm limite `uint128`.
- `fee = ceil(gross · feeBps / 10.000)`, com `0 ≤ feeBps ≤ 200` (`FeeTooHigh` acima disso).
- `fee · 10.000 > gross · 200` reverte com `EffectiveFeeTooHigh`, na proposta e no aceite.
- O comprador paga `gross + fee` e o vendedor recebe `gross`.

Consequências verificadas nos testes: com qualquer tarifa positiva, brutos abaixo de 50 centavos
revertem (a tarifa mínima de 1 centavo passa de 2%); a 200 bps só passam brutos múltiplos de 50
centavos; a 199 bps, brutos abaixo de R$ 100 revertem quando o arredondamento empurra a tarifa
acima de 2% (por exemplo, 51 centavos).

No simulador, o comprador só aceita um bruto se `gross + fee ≤ reserva − 1 centavo` e o
vendedor só se `gross ≥ reserva + 1`. Entre os brutos executáveis, o preço segue a mesma
divisão bilateral do R09 (`gross − V* = θ (B* − V* − fee)`, θ = 0,5), escolhendo o bruto
executável mais próximo desse alvo. Na regra do contrato, a busca em centavos decide a
viabilidade de cada par. O filtro global de spread continua na regra histórica R09.

O contador `pares_bloqueados_contrato` soma ocorrências par-período antes do matching. São
pares do mesmo lote com ganhos estritos na malha livre de um centavo que ficam sem preço
viável após aplicar a malha por lote, o teto efetivo ou os limites `uint128`. Uma ordem pode
compor vários pares no mesmo período e voltar ao livro no período seguinte. O
`bruto.csv` registra **40 ocorrências** em 2.304 trajetórias-política na regra do contrato,
8 na calibração e 32 na avaliação. A maior tarifa efetiva observada foi 2%.

**Testes de equivalência.** A tabela cobre os sete casos de `contracts/test/Market.t.sol`,
incluindo o exemplo da SPEC, a tarifa de 101 bps, o bruto de 53 centavos, o teto exato a
200 bps, o bruto de 1 centavo, o arredondamento que reverte a 200 bps e a tarifa zero.
A suíte também cobre as fronteiras de 49, 50 e 51 centavos, o máximo de `uint128` e máximo
mais um para quantidade, preço e bruto. Inclui 20.000 casos aleatórios contra o oráculo de
`testFuzz_SettlementConservesBothTokens`, busca exaustiva do teto e do preço bilateral,
regressões de liquidação e conferência das fórmulas no `.sol`.
[Testes Python](../economics/tests/test_tarifa_contrato.py)

## Definições

Tudo é medido por trajetória simulada (um **ciclo** = 20 períodos de chegada e até 3 períodos
para liquidar pendências), na mesma semente para todas as políticas.

| Símbolo | Definição |
|---|---|
| Π(τ) | Margem líquida **total** da instituição no ciclo: receita primária (spreads e penalidade) + tarifas − custos variáveis. A margem **incremental** é ΔΠ = Π(τ) − Π(A) |
| U(τ) | Utilidade total dos usuários (BRL-equivalente), como no R09: reservas iniciais como referência, custo de espera deduzido, inclui quem usou o primário e quem desistiu |
| Q(τ) | Volume P2P em EUR (cada transferência contada uma vez). Alternativas: bruto em BRL e número de negócios |
| N(τ) | Novos clientes **admitidos** (potenciais que entraram porque havia P2P) |
| N_at(τ) | Novos clientes **efetivamente atendidos** (executaram no P2P ou no primário) |
| V(τ) | Valor presente **hipotético** de ciclos futuros, a partir do ciclo 1 |

**Modelo de V.** `V = N_at · c_novo · A(ρ_novo) + n_base_p2p · c_base · [A(ρ_base + Δ) − A(ρ_base)]`,
com `A(ρ) = Σ_{k=1..H} (ρ / (1 + d))^k`. A soma começa em k = 1 porque a margem do ciclo
observado já está em Π: **não há dupla contagem**. `c_novo` e `c_base` são contribuições
líquidas por ciclo mantido **já sob a política P2P** (inclusive a canibalização futura). O
segundo termo conta só o ganho de retenção dos clientes de base que usaram P2P; a retenção
que já existiria sem P2P não entra. Cenários (H = 12 ciclos, d = 2% por ciclo):

| Cenário | c_novo | ρ_novo | Retenção da base |
|---|---:|---:|---|
| V0_nulo | 0 | — | — |
| V1_conservador | R$ 5 | 50% | — |
| V2_moderado | R$ 15 | 70% | — |
| V3_aquisicao_retencao | R$ 15 | 70% | +5 p.p. sobre 70%, R$ 10 por ciclo |
| V4_otimista | R$ 30 | 85% | +10 p.p. sobre 70%, R$ 15 por ciclo |

Como referência de escala, dividir a margem média de A de R$ 2.926,90 pela chegada esperada de
200 pontas de base por ciclo dá cerca de R$ 14,6 por ponta esperada. A média atendida observada
foi de 197,95 pontas, o que dá R$ 14,79 por ponta atendida. A contagem atendida de A vem do
custo variável no `bruto.csv`, dividido pelo custo unitário no primário.

**Break-even.** Perda por semente `L = Π(A) − Π(τ)`. Break-even por admitido = `média(L) /
média(N)`; por atendido = `média(L) / média(N_at)`. É o valor presente futuro que **cada**
novo cliente do ciclo precisaria gerar para a instituição empatar com A naquele ciclo. Se a
política se repete a cada ciclo, cada ciclo tem sua perda e sua coorte de novos, então a
comparação ciclo a ciclo continua válida. O IC é bootstrap percentil (2.000 reamostras das
sementes, semente fixa 7). Quando todas as réplicas têm denominador médio nulo, o IC fica
indisponível e a estimativa pontual é preservada se o denominador original for diferente de zero.

## Protocolo

- **Comando único** (a partir de `economics/`, com até 8 processos):

  ```powershell
  python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2
  ```

- **Sementes**: calibração 3001 a 3032 (n = 32), avaliação 4001 a 4064 (n = 64), disjuntas
  entre si e das sementes do R09. A seleção de D e E e os limiares de piloto usam calibração.
  As estimativas de desempenho e os ICs usam avaliação.
- **Números aleatórios comuns**: as 27 políticas de uma semente rodam sobre a mesma entrada
  (chegadas, lotes, reservas e câmbio).
- **Incerteza**: IC t de 95% sobre as diferenças pareadas por semente; razões com bootstrap. É
  incerteza de Monte Carlo sob o modelo, não incerteza sobre o mundo real.
- **Determinismo**: duas execuções completas geraram CSVs, JSONs e SVGs idênticos byte a byte.
  Um teste também compara a execução serial com a paralela.

## Resultados centrais (avaliação, n = 64)

Média por trajetória e diferença pareada contra A, **[IC 95%]**.

| Métrica | A | B: 100 bps − A | D: 200 bps − A |
|---|---:|---:|---:|
| Margem líquida Π (BRL) | 2.926,90 [2.846,40; 3.007,40] | −2.248,01 [−2.327,01; −2.169,02] | **−2.003,55 [−2.075,53; −1.931,57]** |
| Receita primária (BRL) | 3.223,83 | −2.648,29 [−2.738,03; −2.558,54] | −2.648,91 [−2.739,05; −2.558,77] |
| Receita de tarifa (BRL) | 0 | 251,09 [243,39; 258,78] | 494,11 [478,78; 509,43] |
| Custos variáveis (BRL) | 296,93 | −149,19 [−153,47; −144,91] | −151,25 [−155,42; −147,09] |
| Margem primária deslocada (BRL) | 0 | 2.490,24 [2.409,84; 2.570,63] | 2.475,78 [2.394,65; 2.556,91] |
| Utilidade U (BRL-eq.) | 4.100,50 [3.990,34; 4.210,66] | 3.033,57 [2.947,27; 3.119,87] | **2.732,24 [2.652,63; 2.811,85]** |
| Volume P2P Q (EUR) | 0 | 4.318,59 [4.189,00; 4.448,19] | **4.275,00 [4.145,28; 4.404,72]** |
| Volume P2P (BRL, bruto) | 0 | 25.081,46 | 24.705,25 |
| Negócios P2P | 0 | 91,02 | 90,20 |
| Volume primário (EUR) | 9.365,00 | −6.894,38 | −6.943,75 |
| Novos admitidos N | 0 | 48,97 [47,23; 50,71] | 44,83 [43,10; 46,56] |
| Novos atendidos N_at | 0 | 37,14 [35,61; 38,67] | 34,55 [33,08; 36,01] |
| … no P2P / no primário / saíram | — | 26,36 / 10,78 / 11,83 | 25,23 / 9,31 / 10,28 |
| Pontas de base no P2P (= migrações) | 0 | 155,67 | 155,17 |
| Preenchimento (% dos admitidos) | 100 | −5 p.p. [−5; −4] | −4 p.p. [−5; −4] |
| Espera média (períodos) | 0 | 0,43 [0,42; 0,45] | 0,43 [0,41; 0,45] |
| Benefício P2P por ponta (BRL) | — | 13,56 | 12,17 |

Leitura: a perda de margem vem quase toda da **receita primária deslocada** (cerca de
R$ 2.650). A tarifa a 200 bps recupera R$ 494 e os custos variáveis caem R$ 151. O volume P2P
quase não reage à tarifa entre 0 e 200 bps (de 4.355 para 4.275 EUR), porque a folga bilateral
entre os preços primários (cerca de 11,5% do nocional) é muito maior que 2%. Toda ponta de
base que usou P2P teria executado no primário em A (migrações = pontas de base): neste modelo
sintético, a canibalização da base é total.

**B na regra do contrato contra a regra R09** (`T100 − B_r09`, pareado): margem −R$ 5,91
[−8,47; −3,34], tarifa −R$ 7,55 [−7,97; −7,14], utilidade +R$ 4,08 [0,19; 7,98]. A regra
do contrato cobra sobre o bruto (abaixo da referência na média), por isso arrecada um pouco
menos. A diferença é pequena, mas existe: os números do R09 para B não eram exatamente os do
contrato.

**C histórico** (regra R09 a 12%) reproduz A nas 64 sementes (margem R$ 2.926,90, volume P2P
zero). Não é uma política implantável e não entra em D nem em E.

## D: tarifa otimizada dentro do teto

Margem média de calibração: R$ 423,69 a 0 bps, R$ 674,32 a 100 bps, R$ 906,17 a 195 bps,
R$ 913,93 a 199 bps e **R$ 916,62 a 200 bps** (A: R$ 2.945,36). A margem cresce em toda a
grade, então D fica **na borda**: o teto do contrato é a restrição ativa. Isso não é um ótimo
interior e não diz nada sobre tarifas acima de 2%, que o contrato não executa. Dentro da grade,
200 bps é o melhor ponto para a margem e também o pior para a utilidade dos usuários entre as
tarifas P2P.

![Políticas na grade de tarifas](../economics/twin/out/v2/graficos/grade_tarifas.svg)

## E: Pareto e epsilon-restrição

**Fronteira.** Os três objetivos (Π + V, U, Q) são maximizados. Pontos: A e as 24 tarifas da
grade. Em V0 a V3, **todos os 25 pontos são não dominados** na calibração e na avaliação, para
as três definições de volume. Na grade P2P, Π sobe e U cai à medida que a tarifa aumenta.
O Q médio em avaliação cai de 4.355,00 EUR a 0 bps para 4.275,00 EUR a 200 bps, com aumentos
locais de 4.346,56 para 4.349,38 EUR entre 5 e 10 bps e de 4.336,72 para 4.337,34 EUR entre 40
e 50 bps (`resumo.csv`). Em V4, a fronteira inclui 0 e 5 bps na calibração e 0 e 10 bps na
avaliação (`pareto.csv`).

![Fronteira (Π + V, U)](../economics/twin/out/v2/graficos/pareto_margem_utilidade.svg)

**Epsilon-restrição.** Maximizar U sujeito a `Q ≥ Q_min` e
`Π + V ≥ Π(A) − tol · |Π(A)|`, com `Q_min` ∈ {500, 1.000, 2.000} EUR e
`tol` ∈ {0, 10%, 25%, 50%}. A tolerância permite uma queda absoluta de `tol · |Π(A)|` em
relação à margem de A. Aumentar `tol` reduz o piso mesmo quando Π(A) é negativa. Quando Π(A)
é zero, o piso é zero para qualquer tolerância. A mesma regra usa a média de A da amostra
correspondente na seleção, na checagem em avaliação e nos limiares de piloto. Na calibração,
Π(A) foi de R$ 2.945,36 e Q ficou acima de 4.200 EUR para toda a grade P2P.

| Cenário de V | Resultado (para os três Q_min) | Política escolhida e avaliação |
|---|---|---|
| V0_nulo | Inviável em todas as tolerâncias, inclusive 50% | — |
| V1_conservador | Inviável em todas as tolerâncias | — |
| V2_moderado | Viável só com tol = 50% | 0 bps: ΔU = +3.326,25; Δ(Π + V) = −1.218,50 [−1.313,49; −1.123,51] |
| V3_aquisicao_retencao | Inviável com tol = 0; viável com 10% | 70 bps (tol 10%): ΔU = +3.121,88; Δ(Π + V) = −246,10 [−326,74; −165,46]. 0 bps (tol 25% e 50%) |
| V4_otimista | Viável em todas | 0 bps: ΔU = +3.326,25; Δ(Π + V) = +5.725,93 [5.525,49; 5.926,38] |

As 24 escolhas viáveis também cumprem as restrições nas médias de avaliação (`epsilon.csv`).
Em V3 a 200 bps, Δ(Π + V) = −R$ 37,02, com IC 95% de −R$ 110,28 a +R$ 36,24
(`pareto.csv`). O intervalo cruza zero e é compatível com perda ou ganho frente a A. Em V3,
nenhum ponto da grade atinge o piso de tolerância zero na calibração.

**Região inviável e condições mínimas para um piloto** (sem assumir nenhum V;
[`condicoes_piloto.csv`](../economics/twin/out/v2/condicoes_piloto.csv)). Para cada tolerância,
o menor valor presente por novo atendido que torna algum ponto da grade viável é sempre
obtido em 200 bps:

| Tolerância de margem | Π mínimo (calibração) | VP mínimo por novo atendido | c_novo por ciclo com ρ = 50% / 70% / 85% |
|---:|---:|---:|---|
| 0% | R$ 2.945,36 | R$ 59,34 | R$ 61,73 / 27,43 / 13,37 |
| 10% | R$ 2.650,83 | R$ 50,73 | R$ 52,77 / 23,45 / 11,43 |
| 25% | R$ 2.209,02 | R$ 37,80 | R$ 39,32 / 17,47 / 8,52 |
| 50% | R$ 1.472,68 | R$ 16,27 | R$ 16,92 / 7,52 / 3,66 |

Em termos práticos: um piloto que não aceite perder margem só se sustenta, neste modelo, se
houver evidência de que um cliente novo trazido pelo P2P gera cerca de R$ 59 de contribuição
futura descontada, ou se a instituição aceitar explicitamente uma perda de margem como custo de
aquisição. Esses valores são limiares a confrontar com dados reais, não estimativas.

## Break-even por cliente

![Break-even](../economics/twin/out/v2/graficos/breakeven.svg)

| Política | Perda média (BRL) | Por novo admitido [IC] | Por novo atendido [IC] |
|---|---:|---:|---:|
| 0 bps | 2.497,92 | 47,74 [45,40; 50,00] | 63,36 [60,46; 66,38] |
| 100 bps (B) | 2.248,01 | 45,91 [43,61; 48,24] | 60,53 [57,46; 63,65] |
| 200 bps (D) | 2.003,55 | 44,69 [42,28; 47,07] | 58,00 [54,97; 61,06] |

O denominador muda o número em cerca de 30%: por admitido conta também quem entrou e saiu sem
executar (10,28 por trajetória em D). O valor por atendido é o mais conservador para justificar
o P2P. Convertido em contribuição por ciclo mantido para D (H = 12 ciclos,
[`retencao.csv`](../economics/twin/out/v2/retencao.csv)):

| Retenção ρ | d = 0 | d = 2% | d = 5% |
|---:|---:|---:|---:|
| 30% | R$ 135,32 | R$ 139,19 | R$ 144,99 |
| 50% | R$ 58,01 | R$ 60,33 | R$ 63,80 |
| 70% | R$ 25,20 | R$ 26,80 | R$ 29,22 |
| 85% | R$ 11,93 | R$ 13,06 | R$ 14,82 |
| 95% | R$ 6,64 | R$ 7,45 | R$ 8,73 |

## Contrafactual e definições de volume

O contrafactual central (α = 1) supõe que toda margem primária deslocada seria da instituição
sem P2P. Se só uma fração α seria (o resto iria para concorrentes ou não aconteceria),
`Π_α = Π + (1 − α) · margem deslocada`
([`contrafactual.csv`](../economics/twin/out/v2/contrafactual.csv)):

| D (200 bps) | α = 1 | α = 0,75 | α = 0,5 |
|---|---:|---:|---:|
| ΔΠ vs A (BRL) | −2.003,55 [−2.075,53; −1.931,57] | −1.384,60 [−1.436,84; −1.332,37] | −765,66 [−798,80; −732,52] |
| Break-even por atendido | R$ 58,00 | R$ 40,08 | R$ 22,16 |

Mesmo com metade da margem deslocada atribuída a terceiros, D perde margem frente a A. O
contrafactual é a hipótese que mais move o resultado, junto com a penalidade.

Trocar a definição de Q (EUR, bruto em BRL ou número de negócios) **não muda** nenhum conjunto
de Pareto ([`pareto.csv`](../economics/twin/out/v2/pareto.csv), coluna `definicao_volume`).

## Sensibilidade

Um parâmetro por vez, 16 sementes de calibração e 32 de avaliação por variação, grade
reduzida (0, 50, 100, 150 e 200 bps). D foi recalibrado em cada variação e **continuou em 200
bps em todas as 20**. Diferenças de margem de D contra A na mesma variação
([`sensibilidade.csv`](../economics/twin/out/v2/sensibilidade.csv)):

| Variação | Π(A) | ΔΠ de D [IC 95%] | ΔU de D | Q de D (EUR) | Break-even por atendido [IC] |
|---|---:|---:|---:|---:|---:|
| Spread de compra 2% | 2.569,6 | −1.788,7 [−1.872,2; −1.705,2] | 2.331,1 | 4.229,1 | 58,8 [54,8; 62,7] |
| Spread de compra 5% | 3.411,5 | −2.238,4 [−2.355,8; −2.121,1] | 3.257,3 | 4.361,2 | 56,5 [52,9; 60,0] |
| Spread de venda 2% | 2.586,1 | −1.687,8 [−1.773,1; −1.602,6] | 2.345,6 | 4.231,6 | 55,5 [51,2; 59,6] |
| Spread de venda 5% | 3.390,9 | −2.410,4 [−2.527,1; −2.293,6] | 3.233,0 | 4.358,4 | 61,3 [57,8; 64,6] |
| Penalidade 0% | 1.579,0 | −763,1 [−806,7; −719,6] | 1.367,6 | 4.139,1 | 30,0 [27,4; 32,7] |
| Penalidade 10% | 4.308,6 | −3.286,3 [−3.442,1; −3.130,4] | 4.140,5 | 4.377,2 | 80,8 [76,5; 85,0] |
| Custo primário R$ 0,50 | 3.142,3 | −2.152,3 [−2.256,5; −2.048,0] | 2.752,4 | 4.308,4 | 61,5 [57,7; 65,4] |
| Custo primário R$ 3,00 | 2.646,1 | −1.781,6 [−1.875,9; −1.687,3] | 2.752,4 | 4.308,4 | 50,9 [47,6; 54,3] |
| Custo P2P R$ 0,25 | 2.943,8 | −1.958,2 [−2.057,3; −1.859,1] | 2.752,4 | 4.308,4 | 56,0 [52,4; 59,6] |
| Custo P2P R$ 2,00 | 2.943,8 | −2.118,5 [−2.221,5; −2.015,5] | 2.752,4 | 4.308,4 | 60,6 [56,8; 64,4] |
| Elasticidade 0 | 2.943,8 | −1.976,4 [−2.073,1; −1.879,6] | 2.130,6 | 3.628,1 | sem novos clientes |
| Elasticidade 48 | 2.943,8 | −1.961,0 [−2.062,8; −1.859,2] | 2.956,6 | 4.453,4 | 40,7 [38,2; 43,2] |
| Volatilidade 0% | 2.959,8 | −2.021,7 [−2.118,4; −1.925,0] | 2.761,8 | 4.310,0 | 58,9 [55,4; 62,4] |
| Volatilidade 2,5% | 2.926,5 | −1.996,2 [−2.105,7; −1.886,8] | 2.759,9 | 4.306,9 | 56,3 [52,4; 60,3] |
| Chegadas × 0,5 | 1.491,3 | −924,4 [−1.001,4; −847,5] | 1.277,2 | 1.986,9 | 53,2 [48,1; 58,8] |
| Chegadas × 1,5 | 4.432,8 | −3.158,5 [−3.276,1; −3.040,8] | 4.281,3 | 6.755,3 | 63,9 [59,9; 68,2] |
| Vendedores 2,5 por período | 1.888,9 | −990,3 [−1.087,4; −893,2] | 1.639,3 | 2.354,1 | 32,3 [28,5; 36,4] |
| Vendedores 7,5 por período | 4.034,4 | −2.765,2 [−2.865,7; −2.664,8] | 3.574,5 | 5.677,5 | 70,2 [66,7; 73,9] |
| Peso do vendedor 0,25 | 2.943,8 | −2.015,0 [−2.115,7; −1.914,4] | 2.763,4 | 4.308,4 | 57,6 [54,0; 61,3] |
| Peso do vendedor 0,75 | 2.943,8 | −1.993,1 [−2.092,8; −1.893,4] | 2.741,5 | 4.308,4 | 57,0 [53,4; 60,6] |

![Sensibilidade de D](../economics/twin/out/v2/graficos/sensibilidade_D.svg)

D perde margem contra A em todas as variações, com IC inteiramente abaixo de zero. A perda
cresce com a margem primária disponível para canibalizar (spreads, penalidade, liquidez). O
break-even por atendido vai de R$ 30 (sem penalidade) a R$ 81 (penalidade de 10%). A
retenção é tratada de forma analítica na tabela de break-even acima (não exige nova
simulação), e cada cenário de V também aparece por variação no CSV.

## F: segmentação

Não executado. O `SecondaryMarket` tem um único `feeBps` por instância, aplicado igualmente a
todo bruto, sem distinção por cliente, lote ou lado. Segmentar por tipo de cliente exigiria
mudar o contrato e poderia configurar discriminação indevida. A única segmentação compatível
com o contrato atual seria uma instância de mercado por ativo (EUR, USD, GBP) com tarifa
própria; o twin simula só um ativo, então esse caso se reduz a repetir D por ativo com
parâmetros próprios.

## Ganho do usuário versus lucro institucional

As duas grandezas são reportadas separadamente e não se somam em nenhum objetivo:

- **Usuários** ganham com todas as tarifas testadas na grade, de R$ 2.732 (200 bps) a
  R$ 3.326 (0 bps) por trajetória, com espera média de 0,43 período e preenchimento
  4 a 5 p.p. menor.
- **Instituição** perde margem com todas as tarifas testadas na grade, de R$ 2.004 (200 bps)
  a R$ 2.498 (0 bps) por trajetória, sem V.
- A soma ΔU + ΔΠ é positiva (cerca de R$ 730 em D e R$ 830 a 0 bps), porque o P2P também traz
  operadores novos e reduz custos variáveis. Isso é um ganho agregado do modelo, não um lucro
  da instituição.

## Limitações

- Dados 100% sintéticos: chegadas, reservas, spreads, custos e elasticidade são fictícios. Os
  números mostram o método e a direção dos efeitos neste modelo, não o negócio da Glina.
- V é hipotético. Nenhum cenário de V foi estimado; os limiares de break-even dizem quanto
  valor seria preciso, não quanto existe.
- O gerador favorece o atendimento imediato das pontas de base no primário em A. Alterar α
  ajusta contabilmente a margem deslocada, com as mesmas reservas, admissões e execuções.
- A admissão de potenciais usa a economia nominal esperada, ajustada pela fricção de espera,
  antes de observar a liquidez ou a chance de atendimento. A preferência individual aperta a
  reserva de participação e o custo de espera entra em U depois do matching.
- O matching pontua cada par pelo teto de bruto do comprador menos o piso do vendedor. Com
  tarifa sobre o bruto, essa pontuação aproxima o excedente realizado porque a tarifa final
  depende do preço bilateral. O modelo usa lotes inteiros e reserva o matching em centavos
  inteiros para valores que excedem a faixa numérica segura do solver.
- Os ciclos são independentes: não há dinâmica de base de clientes, aprendizado ou reação de
  concorrentes entre ciclos. V é a única ponte entre ciclos e é exógena.
- O ótimo de D é o melhor ponto **da grade**; não há afirmação de ótimo global. Como a margem
  cresce até o teto, D é determinado pelo teto do contrato.
- A elegibilidade, os saldos, a concentração e os lotes inteiros seguem o motor do R09 (lotes
  de mesmo tamanho, venda integral). Expiração, versão de política, `maxFee` e pausa do
  contrato não são modelados; a tarifa é fixa durante a trajetória.
- A sensibilidade usa grade reduzida e menos sementes; altera um parâmetro por vez e não
  explora interações.
- A viabilidade de E é definida pelas médias de calibração e conferida nas médias de
  avaliação. O estudo não exige uma probabilidade mínima de cumprimento por trajetória.
- O IC de Monte Carlo quantifica incerteza amostral sob a especificação do modelo.
- Os gráficos são SVG gerados sem matplotlib (o venv não tem a biblioteca); não há PNG.

## Arquivos

Em [`economics/twin/out/v2/`](../economics/twin/out/v2/): `config.json` (configuração
resolvida), `bruto.csv` (uma linha por semente, política e conjunto), `calibracao.csv`,
`resumo.csv` (nível e diferença pareada contra A com IC para 26 métricas e 27 políticas),
`pareto.csv`, `epsilon.csv`, `condicoes_piloto.csv`, `breakeven.csv`, `contrafactual.csv`,
`sensibilidade.csv`, `retencao.csv`, `web-summary.json` (resumo compacto para um futuro seletor
de cenários na web) e `graficos/*.svg`. Código em
[`economics/glina_econ/twin/`](../economics/glina_econ/twin/): `tarifa_contrato.py`,
`multiobjetivo.py`, `v2.py` e `graficos.py`; a regra do contrato entra no motor por
`simular(..., tarifa_bps=...)`.
