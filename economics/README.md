# glina_econ — formação de preço (R04) e núcleo analítico da simulação (R09)

Pacote Python pequeno que implementa as seções 6.1, 6.2 e 6.3 da `SPEC.md`: memória de
cálculo do preço P2P, valor presente e paridade coberta, barganha de Nash ponderada sobre
preço e taxa, e casamento de ofertas por programação linear.

> **Resultados condicionais ao modelo sintético.** Nenhum dado real é usado. Todos os
> números (cotações, spreads, penalidades, custos, contrafactuais) são fictícios e servem
> para demonstrar e testar o método, não para orientar decisões financeiras.

## Como rodar

A partir da pasta `economics/` (Windows, PowerShell):

```powershell
py -3.12 -m venv .venv                      # ou py -3.11
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest             # testes
.venv\Scripts\python -m glina_econ.quote_example   # memória de cálculo do exemplo 6.1
```

Dependências: apenas `numpy`, `scipy` e `pytest` (versões fixadas em `requirements.txt`).
CVXPY não é necessário: o problema de barganha tem forma fechada.

## Estrutura

| Módulo | Conteúdo |
|---|---|
| `glina_econ/pricing.py` | SPEC 6.1: `B`, `V`, `u_b`, `u_v`, margem incremental, `quote()` com memória de cálculo |
| `glina_econ/discount.py` | SPEC 6.2: valor presente, taxa equivalente, prazo, paridade coberta, decomposição do deságio |
| `glina_econ/bargaining.py` | SPEC 6.3: Nash ponderado em forma fechada, diagnóstico de inviabilidade, baselines |
| `glina_econ/matching.py` | SPEC 6.3: LP bipartido comprador/vendedor (sugestão off-chain) |
| `glina_econ/quote_example.py` | CLI que imprime a memória de cálculo do exemplo 6.1 |
| `tests/` | testes pytest (exemplo 6.1 número a número, casos calculados à mão, verificação numérica) |

## Unidades e números

* `Q` em unidades da moeda estrangeira (ex.: EUR); `x`, `p_b`, `p_v`, `P` em BRL por unidade;
  `B`, `V`, `F`, custos e excedentes em BRL; spreads, penalidade e taxas de juros como fração
  (`0.05` = 5%).
* Dinheiro em `decimal.Decimal` com 50 dígitos internos. `float` na entrada é convertido pela
  representação decimal curta (`5.85` vira `Decimal('5.85')`).
* **Arredondamento por perna:** cada valor que vira quantia em reais (`B`, `V`, `Q·P`, `F`,
  custos) é arredondado ao centavo com `ROUND_HALF_EVEN`. As vantagens são diferenças de
  pernas já arredondadas, então a memória fecha ao centavo e
  `pago pelo comprador = recebido pelo vendedor + taxa` vale exatamente.
* A barganha (6.3) trabalha com valores exatos (sem arredondar `P` e `F`); o arredondamento
  ocorre ao liquidar/exibir via `quote()`.

## 6.1 Formação de preço

| Grandeza | Fórmula |
|---|---|
| Preço de compra direta | `p_b = x (1 + s_b)` |
| Preço de recompra | `p_v = x (1 − s_v)` |
| Custo de compra direta | `B = Q x (1 + s_b) = Q p_b` |
| Valor líquido de resgate | `V = Q x (1 − s_v)(1 − δ) = Q p_v (1 − δ)` |
| Vantagem do comprador | `u_b = B − Q P − F` |
| Vantagem do vendedor | `u_v = Q P − V` |
| Identidade | `u_b + u_v + F = B − V` (não depende de `P`) |
| Margem incremental da instituição | `ΔM = F − C_var − M_perdida + R_novos` |

`CanalDireto` aceita spreads ou preços cotados. Os **preços são a fonte de verdade**: no
exemplo da SPEC, `s_b = 0,20/6` é dízima; calcular `B` a partir do spread arredondado daria
619,99…, por isso `B = Q p_b`. Os spreads implícitos aparecem na memória só para exibição.

**A taxa bruta não é lucro.** `quote()` só calcula `ΔM` quando os três termos do contrafactual
são informados (custos variáveis, margem primária perdida, receita de novos clientes); caso
contrário devolve `None` com aviso. `margem_primaria_contrafactual()` é um auxiliar opcional:
`M_perdida = π_b (B − Q x) + π_v (Q x − V)`, com `π_b`, `π_v` as probabilidades de comprador e
vendedor usarem o canal direto sem o P2P (hipóteses: margem medida contra `x`, penalidade
retida pela instituição, sem custos do canal primário — se houver, informe a margem líquida).

Exemplo 6.1 (reproduzido nos testes): `Q = 100 EUR`, `x = 6`, `p_b = 6,20`, `p_v = 5,80`,
`δ = 5%`, `P = F = 5,85` ⇒ `B = 620`, `V = 551`, comprador paga `590,85` (economiza `29,15`),
vendedor recebe `585` (`34` acima do resgate), instituição recebe `5,85` brutos, soma `69`.

**Margens por ponta e tarifa de indiferença** (análise econômica, seção 2). Com abastecimento a
`x` e penalidade retida: `m_b = B − Q x − k_b^A` e `m_v = Q x − V − k_v^A` = spread de recompra
`Q x s_v` + penalidade sobre a recompra **bruta** `Q x (1 − s_v) δ` (no exemplo, 20 + 29 = 49).
Com frações `α_b`, `α_v` de pontas que migrariam do primário, custo P2P `k_I` e contribuição
incremental `G`: `K = k_I + α_b m_b + α_v m_v − G` e `g_I = F − K` (`margens_por_ponta`,
`custo_liquido_instituicao`, `alpha_maximo_cobertura`). Exemplo: `k_I = 2`, `G = 0` ⇒ `F = 5,85`
cobre a margem só se `α ≤ 3,85/69 ≈ 5,58%`; `α = 50%` ⇒ `K = 36,50`; `α = 100%` ⇒ `K = 71 > 69`:
nenhuma tarifa deixa os três melhor. A margem primária **líquida** deslocada pode ser negativa
(custo primário evitado maior que o spread) e é aceita com sinal.

**Alternativas efetivas `B*`, `V*`.** `u_b`, `u_v` medem a economia frente aos preços do canal direto
(definição da SPEC). O bem-estar usa `g_b = B* − Q P − F` e `g_v = Q P − V*`, com `B*` = desembolso
máximo do comprador e `V*` = recebimento mínimo do vendedor (padrão: `B` e `V`). O “excedente total
vs. cenário sem P2P” é `g_b + g_v + ΔM`; se o contrafactual da margem diz que o comprador não
compraria no canal direto, informe `reserva_comprador` para não misturar cenários.

**Faixa executável em centavos** (`regiao_viavel`, alias `feasible_region`). Ganho estrito de
ambos: `V* < Q P < B* − F`. Devolve o menor centavo acima de `V*` e o maior abaixo de `B* − F`;
códigos `OK`, `TARIFA_ESGOTA_EXCEDENTE` (`B* − F ≤ V*`) e `SEM_VALOR_NA_GRADE` (faixa contínua
sem nenhum centavo), com a mensagem “Sem preço que beneficie as duas partes com esta tarifa”.
No exemplo 6.1 com `F = 5,85`: principal de 551,01 a 614,14 (`5,51 < P < 6,1415`).

**Observação útil para H2.** Se, sem P2P, ambos usariam o canal direto (`π_b = π_v = 1`), a margem
perdida é `(B − Q x) + (Q x − V) = B − V = 69` e o excedente total contra o contrafactual é
`u_b + u_v + ΔM = −C_var + R_novos`. Nesse caso o P2P apenas redistribui a margem primária;
ganho agregado só aparece com clientes novos, operações que não aconteceriam ou custos
primários evitados. É exatamente o que o R09 precisa medir.

## 6.2 Câmbio futuro e deságio

* Valor presente: `VP = M_T / (1 + r)^T`, capitalização composta discreta, **`r` e `T` na mesma
  base** (taxa anual com `T` em anos, etc.). `taxa_equivalente(r, n_o, n_d) = (1 + r)^(n_o/n_d) − 1`
  troca a periodicidade; `prazo_em_anos(dias, "du252" | "dc365" | "dc360")` converte prazos.
* Paridade coberta: `F_{0,T} = x (1 + r_BRL)^T / (1 + r_FX)^T`, sob ausência de arbitragem, taxas
  comparáveis e mesma convenção. **Não é previsão** de câmbio.
* Coerência: o valor presente em BRL de receber `Q` unidades em `T` é `Q x / (1 + r_FX)^T`, que é
  igual a descontar `Q F_{0,T}` a `r_BRL`. Descontar o forward também a `r_FX` seria dupla contagem
  (há teste).
* Validação: `r > −100%`, `T ≥ 0`, spread e penalidade em `[0, 1)`, valores finitos.

**Separação sem dupla contagem** (`decompor_desagio`). Convenção fixa: tempo → spread →
penalidade, cada fator aplicado uma vez sobre o saldo restante:

```
líquido = M_T (1 + r)^(−T) (1 − s) (1 − δ)
D_tempo = M_T − VP      D_spread = VP · s      D_pen = VP (1 − s) δ
M_T = D_tempo + D_spread + D_pen + líquido      (exato, também após arredondar ao centavo)
```

**Venda futura** (`valor_venda_futura`, análise econômica seção 4): aplica a cotação `y_T`, depois
as condições comerciais daquela data e só então desconta: `M_T = Q y_T (1 − s_v)(1 − δ_T)`,
`VP = M_T/(1 + r_d)^T`. O líquido é o mesmo de `decompor_desagio` (fatores multiplicativos); muda
só a atribuição (spread medido em reais futuros em vez de presentes). Exemplo: `Q = 100`, `x = 6`,
`T = 1`, `r_BRL = r_d = 10%`, `r_FX = 4%`, `s_v = 1/30`: forward 6,346153…, líquido futuro 613,46,
VP 557,69, deságio temporal 55,77; sem hedge a 5,40 ⇒ 474,55 e a 6,80 ⇒ 597,58; rendendo 4% em EUR
(104 EUR) ⇒ 580,00. Esse VP pode entrar em `quote(..., reserva_vendedor=...)` como `V*`.
Com curvas em bases diferentes para a mesma data, use `forward_paridade_coberta(x, r_BRL, r_FX, T,
T_fx=...)` com cada prazo na base da sua taxa.

Se a cotação usada já embute o desconto temporal (ex.: preço a termo já trazido a valor
presente), use `r = 0`; caso contrário o tempo seria contado duas vezes. No exemplo 6.1 não
há desconto temporal: `V` usa só spread e penalidade.

## 6.3 Barganha de Nash sobre (P, F)

Excedentes sobre as alternativas de desacordo (`d_b`, `d_v`, `d_i` ≥ 0 são exigências mínimas
além da alternativa de cada agente; `K = C_var + M_perdida − R_novos + d_i`):

```
e_b = B − Q P − F − d_b     e_v = Q P − V − d_v     e_i = F − K
max  Π e_k^{w_k}   s.a.  e_k > 0,  F_min ≤ F ≤ F_max,  P_min ≤ P ≤ P_max
```

**Forma fechada.** `S = e_b + e_v + e_i = B − V − d_b − d_v − K` não depende de `(P, F)`
(utilidade transferível). A mudança de variáveis `a = e_v`, `c = e_i` é afim e bijetora
(`Q > 0`), e o problema vira `max w_b ln(S − a − c) + w_v ln a + w_i ln c` numa caixa em
`(a, c)`. A Hessiana é `−diag(w_v/a², w_i/c²) − (w_b/e_b²)·J` (J = matriz 2×2 de uns), negativa definida: objetivo
estritamente côncavo, ótimo único. Sem limites ativos:

```
e_k* = w_k / (w_b + w_v + w_i) · S,     F* = K + e_i*,     P* = (V + d_v + e_v*) / Q
```

Com limites, o ótimo está no interior relativo de exatamente uma face da caixa (interior,
quatro arestas ou quatro vértices) e é o maximizador da restrição do objetivo ao suporte
afim dessa face (máximo local de função côncava num conjunto convexo é global). Em cada face
o maximizador tem forma fechada, por exemplo com `F` fixo `e_v = w_v/(w_b + w_v) · (S − e_i)`.
O código enumera esses candidatos, descarta os inviáveis e escolhe o de maior objetivo — que
é o ótimo global. Os testes conferem contra `scipy.optimize.minimize` (multi-start) e contra
busca em grade 301×301.

**Viabilidade (critério exato).** Existe `(P, F)` com os três excedentes estritamente
positivos se e só se `S > 0`, `a_hi > 0`, `c_hi > 0` e `max(a_lo, 0) + max(c_lo, 0) < S`, onde
`a_lo/a_hi = Q·P_min/max − V − d_v` e `c_lo/c_hi = F_min/max − K`. Caso contrário
`resolver_nash` devolve `acordo=False`, `P = F = None` e o motivo em português (excedente total
não positivo, teto de taxa abaixo de `K`, preço máximo abaixo do resgate, comprador espremido).
Inviabilidade nunca é escondida; com `S = 0` também não há acordo (só haveria excedente nulo).

Restrição de domínio: `F_min ≥ 0` é obrigatório (subsídio não é suportado, como em `quote()`).
Com teto de tarifa ativo o ótimo fixa `F` no extremo e reparte `W − F` entre comprador e vendedor
na proporção `w_b : w_v` (é a face “F fixo” da enumeração). Pesos extremos que excedam a precisão
de 50 dígitos geram “Sem acordo calculado” explícito, nunca exceção.

**Liquidação em centavos** (`liquidar_nash`). O ótimo contínuo não é um acordo liquidável: arredondar
`Q P*` e `F*` pode zerar o ganho de uma parte. `liquidar_nash` maximiza o mesmo produto de Nash na
malha de centavos (principal `p`, taxa `f`) com ganhos estritamente positivos e os mesmos limites:
para cada `p` o objetivo é côncavo em `f`, logo o melhor `f` inteiro é o piso ou o teto do
maximizador contínuo; os `p` são enumerados exaustivamente até 20.000 centavos de faixa (senão, janela
centrada no ótimo contínuo, sinalizada). Empates ficam com o par mais próximo do ótimo contínuo. O
preço unitário é derivado do principal. Códigos: `OK`, `SEM_ACORDO_CONTINUO`, `SEM_VALOR_NA_GRADE`.
Exemplo com `K = 36,50`, pesos iguais: `Z = 32,50`, `F* = 47,333…`, `P* = 5,618333…`; liquidação com
principal 561,83, taxa 47,33, comprador paga 609,16, ganhos 10,84 / 10,83 / 10,83.

**Política em dois estágios** (recomendada como produto): a instituição publica `F`; comprador e
vendedor repartem `W − F` com peso `θ` do vendedor: `P(F) = (V* + θ (W − F))/Q` (`preco_bilateral`).
Como líder, com excedentes bilaterais uniformes em `[0, W]`, `N(F) = N_0 (1 − F/W)` e
`max N(F)(F − K)` dá `F = (W + K)/2` (`tarifa_lider_uniforme`; `W = 69`, `K = 36,50` ⇒ 52,75). O
resultado depende da curva de demanda suposta.

**Baselines** (`comparar_politicas`):

1. *Preço médio com taxa fixa:* `P = (B + V)/(2Q)`, `F` fixo (a taxa recai sobre o comprador).
2. *Só taxa fixa:* `F` fixo e `P` pela barganha bilateral comprador–vendedor,
   `e_v = w_v/(w_b + w_v) · (B − V − F − d_b − d_v)`, projetado na faixa de preço.

As baselines podem violar a racionalidade individual (ex.: taxa fixa abaixo de `K`); isso é
reportado em `violacoes`. Como a utilidade é transferível, **todas as políticas viáveis têm o
mesmo excedente total `S`**; elas diferem só na divisão. Ganhos agregados (H2) dependem de
participação e novos clientes, a medir no R09.

## 6.3 Casamento de ofertas (LP)

```
max Σ e_ij q_ij,  e_ij = π_i − ρ_j − k  (objetivo "total", padrão)  ou  π_i − f − ρ_j  ("usuarios")
s.a. Σ_j q_ij ≤ D_i                    (demanda da oferta de compra)
     Σ_i q_ij ≤ S_j                    (quantidade da oferta de venda)
     Σ_{j ∈ carteira} q_ij ≤ saldo_c    (saldo agregado por carteira vendedora)
     H_c + Σ_{i ∈ carteira} q_ij ≤ teto_c (concentração agregada por carteira compradora)
     q_ij = 0 se π_i − f < ρ_j (comparado em Decimal) ou par inelegível;   q_ij ≥ 0
```

`π_i` é o preço máximo do comprador (incluindo a taxa), `f` a taxa por unidade (transferência à
instituição), `k` o custo marginal da instituição e `ρ_j` o preço mínimo do vendedor. Os dois
excedentes (total e dos usuários) são sempre reportados, recalculados dos fluxos publicados.
Preço sugerido por par: `ρ_j + (π_i − f − ρ_j)/2`.

* `modo="analitico"`: LP contínuo (`linprog`/HiGHS); cada casamento lista `pendencias` quando não é
  liquidável no MVP (preenchimento parcial, lote fora da unidade mínima de 0,01).
* `modo="mvp"`: programação inteira (`scipy.optimize.milp`, sem dependência extra) com
  preenchimento integral (SPEC 4.3): cada oferta de venda vai inteira a um comprador ou fica fora.

**A saída é sugestão off-chain** (`natureza = "sugestao_off_chain"`, `requer_revalidacao_on_chain =
True`): o contrato revalida guardas e saldos na liquidação e pode rejeitar. Com excedente separável
há empates entre fluxos individuais; os totais por comprador/vendedor são os verificados.

## Limitações

* Modelo estático, `Q` fixo, agentes neutros ao risco com utilidade linear em BRL.
* Contrafactual da instituição é entrada explícita; o pacote não o estima a partir de dados.
* Paridade coberta assume ausência de arbitragem e taxas comparáveis; não modela risco de
  crédito, base ou custos de transação.
* Matching analítico em ponto flutuante; o modo MVP trata ofertas inteiras, mas não modela
  allowance, carência ou jurisdição além da elegibilidade informada — a revalidação on-chain decide.
* Participação exige ganho **estrito** das três partes (`S = 0` não é acordo); a SPEC escreve
  `U_i ≥ d_i`. É uma escolha de política que altera a contagem de acordos no R09.
* Pesos de barganha são hipóteses (poder de negociação), não estimativas.
* Sem dados reais: resultados condicionais ao modelo sintético.

## Digital Twin (R09)

O simulador usa dados 100% sintéticos para comparar o canal primário (A), P2P com tarifa
fixa (B) e P2P com tarifa escolhida para maximizar a margem da instituição (C). Os braços
usam as mesmas chegadas e cotações em cada semente. O ajuste de C usa sementes próprias.

A partir de `economics/` no PowerShell:

```powershell
.venv\Scripts\python -m glina_econ.twin --config twin/config_default.json --out twin/out/default
```

O diretório de saída contém a configuração resolvida, a grade de calibração, métricas por
braço e semente, diferenças pareadas com IC de 95%, sensibilidade e estresses. O câmbio do
primário segue o R04, as ofertas P2P são inteiras e os saldos de BRL e EUR são conferidos a
cada período. Veja o [relatório do experimento](../research/twin-resultados.md) e o
[registro da implementação](../docs/reviews/build-r09.md).

### Experimento v2 (tarifa do contrato e Pareto)

Extensão versionada que não altera o R09. `glina_econ/twin/tarifa_contrato.py` reproduz em
centavos inteiros as regras de bruto, tarifa e teto efetivo do `SecondaryMarket`, e
`simular(config, entrada, tarifa_bps=...)` só executa negociações que o contrato aceitaria
(`tarifa=` mantém a regra original). O experimento compara A, B, o C histórico (não
executável), D (grade de 0 a 200 bps) e E (Pareto e epsilon-restrição com valor futuro
hipotético). Cerca de 6 minutos com 8 processos:

```powershell
.venv\Scripts\python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2
```

Resultados e hipóteses em [`research/twin-v2-pareto.md`](../research/twin-v2-pareto.md).
