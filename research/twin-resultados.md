# Digital Twin R09

**Dados 100% sintéticos.** O experimento mede o efeito de oferecer P2P na margem da
instituição, na utilidade dos usuários e no uso do canal primário sob as hipóteses abaixo.

## Hipóteses

- Compras e vendas de clientes de base e potenciais novos compradores chegam em três
  fluxos Poisson independentes. Cada carteira tem uma necessidade de câmbio. O lote,
  o horizonte, a paciência, a reserva, a vantagem mínima exigida sobre o primário e o
  custo de espera variam entre agentes. O horizonte limita a paciência de compra e
  determina quando a penalidade de venda termina. O câmbio segue
  `x[t+1] = x[t] exp(σ ε[t] − σ²/2)`, com choques normais padrão independentes.
- A executa no primário no momento da chegada. B publica uma tarifa fixa como fração
  de `Qx`. C escolhe uma fração na grade que maximiza a margem média na calibração.
  Os três braços compartilham a entrada latente de cada semente de avaliação. Em
  sensibilidade e estresse, C conserva a tarifa escolhida no cenário central.
- B e C tentam casar lotes de mesmo tamanho a cada período. O solver MVP do R04
  maximiza o excedente bilateral líquido da tarifa entre as arestas executáveis. O preço
  segue a barganha bilateral do R04 e fica em um centavo que entrega ganho estrito aos
  dois usuários. Ao vencer a paciência, cada ordem restante tenta o primário e sai caso
  a cotação ultrapasse sua reserva. O simulador permite o vencimento das ordens que
  chegaram no fim da janela de chegadas.
- Novos clientes são potenciais compradores admitidos somente quando o P2P está
  disponível. A probabilidade de entrada é `1 − exp(−elasticidade × economia)`. A
  economia estimada é a redução fracionária do preço de compra pelo preço bilateral
  entre as cotações diretas, com tarifa publicada, divisão igual e metade da penalidade
  máxima, descontada a fricção de esperar um período quando há paciência. A economia
  tem piso zero. Um admitido pode liquidar no P2P, comprar no primário ou sair.
  Migração conta pontas liquidadas no P2P cuja mesma necessidade liquidou no
  primário em A.
- No primário, a instituição repõe ou vende EUR ao atacado pela referência simultânea e
  retém a penalidade de recompra aplicada sobre o valor após spread. A receita
  primária é a contribuição bruta de spreads e penalidade. Os recebimentos brutos
  de compradores são informados em coluna própria. A margem líquida soma receita
  primária e tarifas e deduz os custos variáveis pagos.

## Reprodução

A partir de `economics/`, com um Python funcional no ambiente virtual:

```powershell
.venv\Scripts\python -m glina_econ.twin --config twin/config_default.json --out twin/out/default
```

Os números vêm de [calibracao.csv](../economics/twin/out/default/calibracao.csv),
[bruto.csv](../economics/twin/out/default/bruto.csv), [resumo.csv](../economics/twin/out/default/resumo.csv),
[sensibilidade.csv](../economics/twin/out/default/sensibilidade.csv) e
[estresse.csv](../economics/twin/out/default/estresse.csv). O
[registro da implementação](../docs/reviews/build-r09.md) contém a saída da suíte e a
configuração usada para executar a venv neste notebook.

## Parâmetros do cenário central

| Grandeza | Valor sintético |
|---|---|
| Janela de chegadas e liquidação das pendências | 20 períodos de chegada e até 3 períodos adicionais |
| Câmbio inicial e volatilidade | 6 BRL/EUR e 1,2% por período |
| Intensidades Poisson por período | 5 compras de base, 5 vendas de base e 4 compradores potenciais |
| Lotes e horizontes | 10, 30 ou 100 EUR. Horizonte máximo de 6 períodos |
| Spread primário e penalidade de venda antecipada | Aproximadamente 3,33% por ponta e penalidade de 5% |
| Vantagem mínima exigida no P2P e custo de espera | Até 0,8% e até 0,2% do nocional por período, respectivamente |
| Elasticidade de entrada e peso do vendedor na barganha | 24 e 0,5 |
| Custos variáveis | R$ 1,50 por ponta primária e R$ 0,75 por negócio P2P |
| Tarifa de B e grade de C | 1% em B. Em C, 0%, 1%, 3%, 5%, 7%, 9% e 12% |
| Sementes | 1001 a 1008 na calibração e 2001 a 2016 na avaliação |

## Avaliação central

C selecionou **12% do nocional**. A margem média de calibração foi de **R$ 2.899,30**
nessa tarifa e de **R$ 2.465,41** na candidata seguinte, de 9%. Na avaliação, a tarifa
de 12% esgotou a folga bilateral em todo o cenário central. C reproduziu A, com
margem média de **R$ 3.046,53** e zero execuções P2P.

B admitiu em média **51,25** novos clientes por trajetória. Desse grupo, **9,81**
executaram no primário, **27,38** executaram no P2P e **14,06** saíram sem execução.
A margem primária líquida das pontas que migraram foi de **R$ 2.622,65** em A.
A utilidade total dos usuários aumentou em B, enquanto a margem institucional
caiu para **R$ 669,12**. A política C maximizou a margem na grade de calibração e
deixou de gerar o ganho de utilidade observado em B.

Valores por trajetória, com diferenças pareadas em média **[IC de 95%]**. Para
preenchimento e spread, a média de A é dada em % e as diferenças em pontos
percentuais. Razões com denominador zero aparecem como zero, incluindo o benefício
P2P nos braços sem negócio.

| Métrica | Média de A | B − A | C − A | C − B |
|---|---:|---:|---:|---:|
| Margem líquida (BRL) | 3.046,53 | −2.377,41 [−2.552,27 a −2.202,55] | 0,00 [0,00 a 0,00] | 2.377,41 [2.202,55 a 2.552,27] |
| Receita primária (BRL) | 3.353,09 | −2.808,36 [−3.007,00 a −2.609,72] | 0,00 [0,00 a 0,00] | 2.808,36 [2.609,72 a 3.007,00] |
| Receita de tarifa (BRL) | 0,00 | 273,41 [255,27 a 291,55] | 0,00 [0,00 a 0,00] | −273,41 [−291,55 a −255,27] |
| Custos variáveis (BRL) | 306,56 | −157,55 [−167,15 a −147,94] | 0,00 [0,00 a 0,00] | 157,55 [147,94 a 167,15] |
| Utilidade total dos usuários (BRL-eq.) | 4.236,47 | 3.129,91 [2.923,32 a 3.336,51] | 0,00 [0,00 a 0,00] | −3.129,91 [−3.336,51 a −2.923,32] |
| Novos clientes | 0,00 | 51,25 [47,53 a 54,97] | 0,00 [0,00 a 0,00] | −51,25 [−54,97 a −47,53] |
| Novos que executaram no primário | 0,00 | 9,81 [7,91 a 11,71] | 0,00 [0,00 a 0,00] | −9,81 [−11,71 a −7,91] |
| Migrações (pontas) | 0,00 | 162,00 [154,85 a 169,15] | 0,00 [0,00 a 0,00] | −162,00 [−169,15 a −154,85] |
| Saídas de admitidos | 0,00 | 14,25 [11,67 a 16,83] | 0,00 [0,00 a 0,00] | −14,25 [−16,83 a −11,67] |
| Volume P2P (EUR) | 0,00 | 4.513,12 [4.239,04 a 4.787,21] | 0,00 [0,00 a 0,00] | −4.513,12 [−4.787,21 a −4.239,04] |
| Volume primário (EUR) | 9.583,12 | −7.265,62 [−7.779,21 a −6.752,04] | 0,00 [0,00 a 0,00] | 7.265,62 [6.752,04 a 7.779,21] |
| Preenchimento | 100,00 | −5,55 [−6,49 a −4,61] | 0,00 [0,00 a 0,00] | 5,55 [4,61 a 6,49] |
| Espera média (períodos) | 0,000 | 0,452 [0,412 a 0,493] | 0,000 [0,000 a 0,000] | −0,452 [−0,493 a −0,412] |
| Spread efetivo | 5,79 | −4,60 [−4,82 a −4,38] | 0,00 [0,00 a 0,00] | 4,60 [4,38 a 4,82] |
| Benefício P2P por ponta (BRL) | 0,00 | 13,67 [13,11 a 14,23] | 0,00 [0,00 a 0,00] | −13,67 [−14,23 a −13,11] |
| HHI de volume | 0,00830 | −0,00129 [−0,00142 a −0,00117] | 0,00000 [0,00000 a 0,00000] | 0,00129 [0,00117 a 0,00142] |

## Sensibilidade e estresse

As diferenças de margem são em BRL por trajetória, em média **[IC de 95%]**.
A sensibilidade altera um parâmetro de cada vez. A tarifa de B e a taxa de
chegada variam, respectivamente, como fração do nocional e como multiplicador das
três intensidades Poisson.

| Variação | B − A | C − A |
|---|---:|---:|
| Tarifa de B de 0,5% | −2.518,87 [−2.707,51 a −2.330,22] | 0,00 [0,00 a 0,00] |
| Tarifa de B de 5% | −1.339,49 [−1.435,42 a −1.243,57] | 0,00 [0,00 a 0,00] |
| Volatilidade de 0% | −2.352,83 [−2.512,84 a −2.192,82] | 0,00 [0,00 a 0,00] |
| Volatilidade de 2,5% | −2.409,26 [−2.602,99 a −2.215,53] | 0,00 [0,00 a 0,00] |
| Elasticidade de 0 | −2.273,15 [−2.417,20 a −2.129,10] | 0,00 [0,00 a 0,00] |
| Elasticidade de 48 | −2.369,18 [−2.563,98 a −2.174,38] | 0,00 [0,00 a 0,00] |
| Penalidade de 0% | −1.057,79 [−1.141,45 a −974,14] | 0,00 [0,00 a 0,00] |
| Penalidade de 10% | −3.743,95 [−4.017,66 a −3.470,24] | −988,63 [−1.071,31 a −905,95] |
| Taxa de chegada × 0,5 | −1.079,94 [−1.189,44 a −970,45] | 0,00 [0,00 a 0,00] |
| Taxa de chegada × 1,5 | −3.689,88 [−3.956,16 a −3.423,60] | 0,00 [0,00 a 0,00] |

Com penalidade de **10%**, a folga bilateral passa a acomodar a tarifa de C,
que negocia **3.661,88 EUR** por trajetória. C aumenta a utilidade dos usuários
em **R$ 1.121,17 equivalentes** frente a A (IC de 95% de **R$ 1.033,55 a R$
1.208,79**) e perde **R$ 988,63** de margem. B perde margem frente a A nas
variações avaliadas, inclusive com tarifa de 5%.

| Estresse | Margem B − A | Margem C − A | Volume P2P médio de B (EUR) | Volume P2P médio de C (EUR) |
|---|---:|---:|---:|---:|
| Volatilidade de 6% por período | −2.501,01 [−2.783,00 a −2.219,02] | 0,00 [0,00 a 0,00] | 4.495,62 | 0,00 |
| Liquidez vendedora de 0,75 chegada por período | −200,42 [−276,71 a −124,14] | 0,00 [0,00 a 0,00] | 744,38 | 0,00 |

Com poucos vendedores, B desloca menos volume do primário e sua perda de
margem é menor em valor absoluto. Nos dois estresses, a tarifa congelada
de C ainda impede a negociação e reproduz o primário.

## Métricas e limites da interpretação

- O volume primário soma as pontas que executam nesse canal. O P2P conta cada
  transferência uma vez. A taxa de preenchimento é a fração de admitidos que
  executam. A espera média inclui saídas após expiração. O HHI usa a participação
  de cada carteira cliente no volume de pontas executadas em ambos os canais.
- O spread efetivo agrega, ponderado pelo nocional, a diferença entre o preço pago
  e a referência para compradores e entre a referência e o preço recebido para
  vendedores. Ele inclui tarifa e penalidade. O benefício P2P é o excedente médio
  por ponta sobre a reserva executável naquele período. A utilidade total inclui
  ambas as rotas e a desistência na população latente, usando as reservas iniciais
  como referência e deduzindo o custo de espera.
- O intervalo t pareado de 95% usa o desvio amostral das diferenças por semente.
  A incerteza é de Monte Carlo sob o modelo. Cada intervalo é pontual, com as
  demais hipóteses e a tarifa selecionada fixas.
- Cada carteira faz uma operação. O HHI reflete principalmente o número de carteiras
  efetivamente atendidas e a distribuição dos lotes. Financiamento e hedge no
  atacado são instantâneos. A aquisição usa uma aproximação da economia, sem
  estimar a chance real de encontrar contraparte. O modelo assume acesso ao
  primário e elegibilidade contratual. A penalidade é comercial, e o horizonte
  representa um prazo sintético. Dados de mercado e comportamento observado seriam
  necessários para extrapolar os efeitos.
