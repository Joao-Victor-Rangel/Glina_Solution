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
max Σ (π_i − f − ρ_j) q_ij
s.a. Σ_j q_ij ≤ D_i            (demanda do comprador)
     Σ_i q_ij ≤ S_j            (saldo do vendedor)
     H_i + Σ_j q_ij ≤ teto_i   (concentração da posição final)
     q_ij = 0 se π_i − f < ρ_j ou par inelegível;   q_ij ≥ 0
```

`π_i` é o preço máximo do comprador (incluindo a taxa), `f` a taxa por unidade e `ρ_j` o preço
mínimo do vendedor. Preço sugerido por par: `ρ_j + (π_i − f − ρ_j)/2`. Resolvido com
`scipy.optimize.linprog` (HiGHS), em ponto flutuante, para quantidades divisíveis. **A saída é
sugestão off-chain** (`natureza = "sugestao_off_chain"`, `requer_revalidacao_on_chain = True`):
o contrato revalida guardas e saldos na liquidação e pode rejeitar. Com excedente separável há
empates entre fluxos individuais; os totais por comprador/vendedor são os verificados.

## Limitações

* Modelo estático, `Q` fixo, agentes neutros ao risco com utilidade linear em BRL.
* Contrafactual da instituição é entrada explícita; o pacote não o estima a partir de dados.
* Paridade coberta assume ausência de arbitragem e taxas comparáveis; não modela risco de
  crédito, base ou custos de transação.
* Matching em ponto flutuante e divisível; lotes indivisíveis exigiriam programação inteira.
* Pesos de barganha são hipóteses (poder de negociação), não estimativas.
* Sem dados reais: resultados condicionais ao modelo sintético.
