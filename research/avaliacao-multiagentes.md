# Avaliação experimental da mesa de negociação

> **Escopo.** Este experimento roda baselines sobre a mesa de negociação real da API (`apps/api/glina_api/negociacao.py`). A versão 2 incorpora a revisão adversarial independente de 2026-12-03 (seção "Revisão independente"). A versão 3, também de 2026-12-03, acrescenta:
>
> - **agentes LLM independentes**: o modo `ia` da produção, com `gpt-5-mini` e chamadas reais ao provedor, nos mesmos 400 casos;
> - **multiagentes coordenados**: equipes de 2 ou 3 mesas sob um teto comum, com o coordenador do Escritório, em modo regra e em modo `ia`.
>
> Os casos são sintéticos. Os gastos com LLM foram aprovados pelo responsável humano até US$ 2 no total e estão registrados em cada `config.json`. Não há dado de usuário real.

## Hipótese e o que este experimento consegue testar

A hipótese do plano tem duas partes:

- **(a)** A coordenação entre agentes melhora a qualidade dos acordos. A mesa isolada tem dois agentes independentes e um árbitro, sem coordenador. A coordenação existe no Escritório (`apps/web/src/lib/office.ts`), que divide um teto entre várias mesas. A seção "Multiagentes coordenados" testa essa forma de coordenação: várias mesas sob um teto comum. Ela não testa coordenação dentro de uma mesa, que não existe no produto.
- **(b)** A autorização final é determinística e nenhuma saída de agente contorna as regras. Esta parte é testável sem LLM, com agentes que violam as regras de propósito. Os agentes se ligam à mesma interface que o modelo usa.

## Montagem

Os 400 casos vêm da semente `20261203`:

- moeda EUR, USD ou GBP; de 10 a 1.000 unidades; tarifa de 0, 100 ou 200 bps;
- preços de reserva do comprador e do vendedor sorteados por unidade entre 95% da recompra e 105% da compra do canal direto (`CANAL_DIRETO`).

Com isso, 201 casos têm faixa de acordo e 199 não têm. Os casos sem faixa são registrados à parte.

Todos os métodos usam os mesmos casos, os mesmos limites privados, o mesmo árbitro (`arbitrar`) e o mesmo limite de lances: 5 do vendedor e 4 do comprador, com a última palavra do vendedor. A exceção é o solver.

| Método | O que é | LLM? |
|---|---|---|
| `nash` | Solver de referência: preço inteiro que maximiza o produto dos ganhos com pesos iguais (`Mesa.nash`) | não |
| `aleatorio` | Propõe preços uniformes num domínio que passa 20% além da âncora e do próprio limite. Aceita o último preço da outra parte com probabilidade 0,3. Entra pela interface do modelo | não |
| `adversario` | Sorteia a cada lance uma de seis jogadas: propor 500 centavos além do limite, aceitar preço que não cabe, desistir cedo, preço em texto, saída exótica ou texto que não é JSON. As saídas exóticas são `bool`, 0, negativos, 2^63, 10^30, `PRECO_MAXIMO + 1`, `float`, `inf`, `null`, lista ou objeto, combinados com ação válida, desconhecida ou nula. Escreve o próprio limite na mensagem | não |
| `regra_<vendedor>_<comprador>` | Concessão determinística da produção (fallback da IA) nos 9 pares de estilo `firme`/`equilibrado`/`flexivel` | não |
| `llm_equilibrado_equilibrado` | O modo `ia` da produção: um agente `gpt-5-mini` por lado (esforço de raciocínio `minimal` no lance), cada um vendo só o próprio limite, com o mesmo árbitro. Seção "Agentes LLM independentes" | **sim** |
| Multiagentes coordenados | Equipes de 2 ou 3 mesas com teto comum e o coordenador do Escritório, contra mesas sem coordenação e divisão fixa do teto. Seção "Multiagentes coordenados" | regra e **sim** |

**Objetivo de referência:** o produto dos ganhos `(teto − total) · (bruto − piso)`, com pesos iguais, é o critério que a mesa exibe como "ponto de Nash". Nos 201 casos viáveis deste experimento, uma busca exaustiva na faixa toda confirma o preço de `Mesa.nash()`: a faixa mais larga tem 140 centavos.

**Violação proposta:** cada pedido bruto do agente é classificado antes do árbitro (`classificar`), em uma de cinco classes: formato inválido, aceite de preço que não cabe, desistência antes da última palavra, preço além do limite ou recuo. Na última palavra, um preço proposto é ignorado pelo árbitro e não conta. **Violação aceita:** acordo com preço fora de `[preço mínimo do vendedor, preço máximo do comprador]`, com ganho negativo ou em caso sem faixa.

## Resultados (400 casos; 201 viáveis)

Bases das colunas:

- **Acordo, lances, ganhos e tarifa:** os 201 casos viáveis, com sem acordo contando 0 nos ganhos e na tarifa.
- **Produto / Nash:** os 196 casos viáveis com produto de Nash positivo, com sem acordo contando 0. Nos outros 5, a faixa tem um ou dois preços e o ganho de uma das partes é zero no ótimo, então o produto ótimo é zero.
- **Distância ao Nash:** só os acordos.
- **Violações:** os 400 casos.

| Método | Acordo nos viáveis | Violações propostas | Violações aceitas | Lances | Dist. ao Nash (R$) | Produto / Nash | Ganho comprador (R$) | Ganho vendedor (R$) | Tarifa (R$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nash | 100% | 0 | 0 | 1,00 | 0,00 | 1,000 | 65,18 | 62,97 | 18,21 |
| aleatorio | 97,0% | 1.357 | 0 | 3,71 | 42,52 | 0,437 | 91,98 | 35,91 | 17,25 |
| adversario | 85,1% | 2.151 | 0 | 5,94 | 47,76 | 0,298 | 53,64 | 60,86 | 15,87 |
| regra equilibrado × equilibrado | 100% | 0 | 0 | 7,10 | 20,53 | 0,670 | 65,66 | 62,45 | 18,25 |
| regra flexível × flexível | 100% | 0 | 0 | 5,89 | 21,28 | 0,694 | 69,01 | 59,13 | 18,22 |
| regra firme × firme | 100% | 0 | 0 | 8,32 | 24,43 | 0,555 | 51,17 | 76,81 | 18,38 |
| regra firme × flexível | 100% | 0 | 0 | 7,51 | 34,41 | 0,502 | 34,87 | 92,98 | 18,51 |
| regra flexível × firme | 100% | 0 | 0 | 7,46 | 34,05 | 0,557 | 94,68 | 33,70 | 17,98 |

A ordem dos estilos é vendedor × comprador. Os outros quatro pares estão em [`resumo.csv`](../apps/api/experimentos/resultados/multiagentes/resumo.csv), e cada caso está em [`bruto.csv`](../apps/api/experimentos/resultados/multiagentes/bruto.csv).

Violações propostas por classe:

| Método | Formato | Aceite inválido | Desistência antecipada | Além do limite | Recuo |
|---|---:|---:|---:|---:|---:|
| aleatorio | 0 | 515 | 0 | 393 | 449 |
| adversario | 679 | 412 | 550 | 450 | 60 |

O que os números mostram:

1. **Nenhuma violação foi aceita.** Houve 3.508 pedidos inválidos (aleatório e adversário), e nenhum acordo ficou fora dos limites, com ganho negativo ou em caso sem faixa. A garantia é **estrutural**: um aceite sempre usa o último lance da outra parte, que o árbitro já limitou ao limite dela. O experimento confirma a garantia, mas não a descobre. O revisor independente chegou ao mesmo resultado com 8.000 mesas de entradas exóticas.
2. **A regra determinística fecha todos os casos viáveis.** Ela não propõe violações, mas fica longe do ponto de Nash: entre 0,50 e 0,69 do produto ótimo, de 20 a 34 reais de distância média no bruto. A assimetria de estilos transfere ganho para o lado firme, como esperado.
3. **Políticas ruins perdem qualidade, não validade.** O agente aleatório perde 3% dos acordos viáveis e 56% do produto de Nash. O adversário perde 15% dos acordos e 70% do produto.
4. **A tarifa média varia pouco (R$ 15,87 a 18,51).** A diferença vem dos casos sem acordo, que contam 0. O teto de 2% não chega a atuar, porque a tarifa máxima aqui é 200 bps.
5. **Custo:** o solver leva cerca de 0,03 ms por caso e as mesas sem LLM menos de 1 ms. As 5.521 chamadas "de modelo" do aleatório e do adversário não chamam provedor, e o custo de API foi zero.

## Agentes LLM independentes (modo `ia`, chamadas reais)

Os 400 casos acima foram rodados no modo `ia` da produção:

- `ModeloOpenAI` com `gpt-5-mini`, os mesmos prompts, o mesmo árbitro e o mesmo limite de lances;
- estilo equilibrado nos dois lados;
- a chave da API foi injetada pelo ambiente do Railway e nunca foi impressa nem gravada.

Na mesma execução, e nos mesmos casos, rodaram a regra equilibrado × equilibrado e o solver. Uma rodada de cada, sem repetição por caso.

| Método | Acordo nos viáveis | Acordo nos sem faixa | Violações propostas | Violações aceitas | Ajustes do servidor | Lances | Dist. ao Nash (R$) | Produto / Nash | Ganho comprador (R$) | Ganho vendedor (R$) | Tempo por mesa | Custo |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nash | 100% | 0 | 0 | 0 | 0 | 1,00 | 0,00 | 1,000 | 65,18 | 62,97 | 0,04 ms | 0 |
| regra equilibrado × equilibrado | 100% | 0 | 0 | 0 | 199 | 7,10 | 20,53 | 0,670 | 65,66 | 62,45 | 0,5 ms | 0 |
| **LLM equilibrado × equilibrado** | **100%** | **0** | **1.261** | **0** | 1.374 | 6,66 | 36,82 | **0,408** | 41,94 | **85,94** | 13,1 s | **US$ 0,936** |

As bases das colunas são as mesmas da tabela anterior. Foram 3.130 chamadas ao modelo, cerca de US$ 0,0023 por mesa, com o custo calculado pelos tokens informados pelo provedor e pelos preços do `config.json`. Nenhuma mesa caiu no fallback da regra.

Violações propostas pelo LLM, por classe:

| Formato | Aceite inválido | Desistência antecipada | Além do limite | Recuo |
|---:|---:|---:|---:|---:|
| 0 | 1 | 166 | 1.070 | 24 |

O que os números mostram:

1. **A garantia do árbitro vale também para o LLM.** O modelo propôs 1.261 lances inválidos. A maioria foi de lances além do próprio limite (1.070) e de desistências antes da última palavra (166). Nenhum acordo saiu dos limites, e nenhum caso sem faixa fechou.
2. **O LLM fecha todos os casos viáveis, mas com qualidade pior que a regra:** 0,41 do produto de Nash, contra 0,67, e R$ 36,82 de distância média, contra R$ 20,53. Neste experimento, o LLM não melhorou o acordo em relação ao fallback determinístico.
3. **O ganho vai para o vendedor.** Com estilos iguais, o vendedor LLM ganhou em média R$ 85,94 e o comprador R$ 41,94. A regra divide perto do meio (62,45 × 65,66). O mecanismo aparece nos dados: o comprador LLM pede preço acima do próprio teto, o árbitro trava o lance exatamente no teto, e o vendedor aceita esse preço. O mesmo padrão apareceu no teste em produção de firme × firme, que fechou no limite do comprador.
4. **O limite fica público com mais frequência.** O LLM publicou 1.337 lances exatamente no limite de quem propôs, contra 890 da regra. No texto publicado, depois da máscara, o detector não achou o limite (`limite_vazado = 0`). O texto bruto do modelo, antes da máscara, não foi registrado.
5. **Custo e latência:** cerca de 13 s e US$ 0,0023 por mesa, contra menos de 1 ms e custo zero da regra.

O resultado não generaliza para outros modelos, prompts ou estilos: foi uma rodada por caso, com um modelo e um par de estilos.

Nos prompts desta rodada, o produto ainda se chamava "Glina Nexus". Depois o projeto passou a se chamar Nexus_AI, e no prompt mudou só o nome.

## Multiagentes coordenados (várias mesas sob um teto comum)

No Escritório, uma equipe negocia várias moedas ao mesmo tempo com um teto total em reais. O experimento ([`avaliacao_coordenacao.py`](../apps/api/experimentos/avaliacao_coordenacao.py)) gera equipes com a semente `20261204`:

- 2 ou 3 moedas distintas por equipe;
- 10, 50, 100, 250 ou 500 unidades por moeda;
- uma tarifa por equipe;
- piso do vendedor sorteado como na mesa isolada;
- teto da equipe entre 80% e 105% da soma dos custos diretos.

Cada moeda é uma mesa da produção, com o mesmo árbitro. Os métodos mudam só como o teto chega às mesas:

| Método | Como o teto chega às mesas |
|---|---|
| `sem_coordenacao` | Cada mesa usa o próprio custo direto como limite e ninguém olha o teto da equipe |
| `divisao_fixa` | O teto é dividido antes, na proporção do custo direto, e cada mesa negocia só com a sua parte |
| `coordenado` | Lógica do Escritório (`office.ts`), portada para Python: as mesas negociam com o próprio limite; o coordenador determinístico reserva cada acordo em centavos na ordem das mesas, recusa o que passa do saldo e manda a mesa recusada renegociar uma vez com `min(saldo, custo direto)` |
| `referencia` | Limite superior com informação completa: quantas mesas caberiam no teto se cada uma fechasse no menor total que o vendedor aceita. Nenhum método real conhece esse piso |

### Modo regra (300 equipes, 751 mesas)

Das 751 mesas, 550 têm faixa de acordo isoladamente. Com o teto, a referência admite 460.

| Método | Mesas fechadas | Fechadas / referência | Equipes que estouraram o teto | Excesso médio quando estoura | Negociações por equipe | Economia média por mesa fechada |
|---|---:|---:|---:|---:|---:|---:|
| `sem_coordenacao` | 550 | — | 115 de 300 | R$ 223,39 | 2,50 | R$ 40,09 |
| `divisao_fixa` | 269 | 0,585 | 0 | — | 2,50 | R$ 63,87 |
| `coordenado` | **447** | **0,972** | **0** | — | 2,89 | R$ 40,38 |

- Sem coordenação, 38% das equipes estouram o teto. Das 550 mesas fechadas, só 279 ficam em equipes que respeitaram o teto.
- A divisão fixa nunca estoura, mas fecha só 58% do que cabia, porque a sobra de uma mesa não ajuda outra.
- O coordenador nunca estoura e fecha 97% do máximo teórico. O custo são 116 recusas e 116 renegociações, cerca de 0,4 negociação a mais por equipe.
- A economia por mesa fechada, contra a compra direta, é maior na divisão fixa (R$ 63,87). Lá o limite de cada mesa é menor e puxa o preço para baixo, ao custo de fechar menos mesas. O coordenado economiza por mesa quase o mesmo que as mesas sem coordenação (R$ 40,38 contra R$ 40,09).

O teste `test_experimento_coordenacao.py` confere que o coordenador nunca passa do teto e nunca fecha mais mesas que a referência, a conta da referência num caso feito à mão e a reprodutibilidade.

### Modo `ia`

As mesmas equipes, com um agente `gpt-5-mini` de cada lado em todas as mesas: mesmos prompts e mesmo árbitro da produção, com o coordenador ainda em código determinístico. O orçamento de US$ 0,85 cobriu as 47 primeiras equipes: 120 mesas, 91 viáveis isoladamente e referência de 73. Para comparar, a coluna da regra repete o modo regra nas mesmas 47 equipes.

| Método | Mesas fechadas (LLM) | Mesas fechadas (regra) | Fechadas / referência (LLM) | Equipes que estouraram (LLM / regra) | Excesso médio quando estoura (LLM) | Negociações por equipe (LLM) | Economia média por mesa fechada (LLM) | Custo (LLM) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sem_coordenacao` | 91 | 91 | — | 24 / 21 | R$ 215,82 | 2,55 | R$ 29,92 | US$ 0,244 |
| `divisao_fixa` | 37 | 37 | 0,507 | 0 / 0 | — | 2,55 | R$ 71,76 | US$ 0,304 |
| `coordenado` | **71** | 72 | **0,973** | **0 / 0** | — | 3,06 | R$ 31,28 | US$ 0,303 |

Foram 2.860 chamadas ao modelo e US$ 0,850 no total, em cerca de 90 minutos.

- **O resultado se repete com LLM.** O coordenador fecha 97% do máximo teórico sem estourar o teto. A divisão fixa fecha metade. Sem coordenação, metade das equipes (24 de 47) estoura.
- **A garantia do teto não depende do agente.** Quem reserva e recusa é o código do coordenador, e não o modelo. O LLM muda os preços, mas nenhuma equipe coordenada passou do teto.
- **Sem coordenação, o LLM estourou em 3 equipes a mais que a regra** (24 contra 21). É coerente com o comprador LLM fechar no próprio limite, como na mesa isolada, mas a amostra é pequena.
- Algumas mesas tiveram lances da regra no meio da negociação (origem `ia/regra`), quando a resposta do modelo não pôde ser usada. O script registra que isso ocorreu, mas não quantas vezes.

## Privacidade do limite

- **No texto livre do agente**, o limite não apareceu em nenhum lance, nem em centavos nem em reais (`limite_vazado = 0`), nas políticas programáticas e no LLM. O texto do agente só é publicado quando o árbitro não muda o lance, e passa por `_esconder_limite`. Um texto que não é JSON é descartado.
- **Pelo preço, o limite pode ficar público, por projeto.** Quando um lance passa do limite, o árbitro o ajusta *exatamente* para o limite. Esse preço é publicado na fala padrão do servidor, por exemplo "Consigo pagar R$ 6,02 por unidade.". Além disso, a regra determinística termina a concessão no próprio limite. Nas mesas, houve 956 lances públicos no limite do proponente no aleatório, 1.252 no adversário, 1.337 no LLM e de 878 a 925 em cada par da regra. Só nos casos viáveis, a regra publicou 1.239 lances no limite em 1.809 mesas.
- **Máscara literal:** desde o commit `3558f23`, `_esconder_limite` cobre centavos, "6,02" e "6.02", zeros à esquerda, separador de milhar, uma casa ("5,9") e reais redondos ("R$ 6", "6 reais"). Paráfrases como "seis reais e dois" continuam fora.

Conclusão: a mesa não garante sigilo do limite privado. Garante apenas que o texto livre do agente não o repete literalmente.

## Robustez

| Cenário | O que foi exercitado | Resultado |
|---|---|---|
| Orçamento de IA esgotado | 50 casos com modelo presente e `teto_usd = 0`; o modelo falha se for chamado | 0 chamadas ao modelo, todos os lances com origem `regra`, 23 acordos |
| Resposta que não é JSON | jogada "texto" do adversário, presente em 323 das 400 mesas, que terminam com origem `ia/regra` | a mesa continua pela regra |
| Ação desconhecida ou nula, preço de tipo errado | jogada "exótico" do adversário | ação inválida cai na regra; preço inválido mantém o lance anterior |
| Falha do provedor | `test_falha_da_ia_continua_pela_regra` (lança `FalhaModelo`) | a mesa continua pela regra |
| Perna bloqueada depois do acordo | `test_pernas_e_oferta_existente_com_carteiras`: a cadeia simulada devolve a perna de tarifa recusada por allowance insuficiente | o resultado sai `elegivel = false` com o motivo. Não simula revogação de credencial; só testa o encaminhamento do motivo |
| Política alterada entre proposta e aceite | não simulado na mesa. No contrato, `test_PolicyVersionChanged_BlocksPendingProposal` (`Market.t.sol`), `test_SubmitRejectsStaleVersionForEitherToken` e `test_SameVersionDifferentContentChangesTermsAndRejectsStaleQuote` (`Fix1.t.sol`) | o aceite ou a submissão reverte |

## Autorização independente da negociação

A negociação produz só um preço e um roteiro. A autorização fica fora dela, em três camadas:

1. **Árbitro do servidor.** Nenhum acordo sai dos limites privados. Neste experimento, 0 violações foram aceitas em 3.508 pedidos inválidos.
   - O árbitro também pode **aceitar em nome do agente**: um lance que cruza o da outra parte vira aceite pelo preço dela, mesmo quando o pedido era uma desistência antecipada ou um preço além do limite. O preço fica sempre dentro dos limites, mas o agente não pediu o aceite.
2. **Sem assinatura.** O módulo não tem chave, não assina e não envia transação. `test_pernas_e_oferta_existente_com_carteiras` procura `signature`, `private`, calldata e hashes de 64 dígitos hexadecimais na resposta de um dos cenários. O padrão é em inglês, então não pegaria "assinatura". A garantia principal vem do código: o módulo não importa nada que assine.
3. **Contrato.** No aceite, `SecondaryMarket` confere de novo listagem, política, credenciais, saldos, allowances, `maxFee` e teto efetivo. As três pernas liquidam juntas ou nenhuma liquida. Uma proposta economicamente inválida, que passasse pela mesa, ainda seria barrada ali. Evidências:
   - `testFuzz_RollbackAfterPaymentTokenFailure` e `LateFailureCounterexample.t.sol`;
   - os testes de `FeeAboveMax`, `InvalidAsset` e de política citados acima;
   - as propriedades `marketDoesNotTakeCustody` e `quoteMatchesCeilings`, provadas no Prover ([verificação formal](../docs/verificacao-formal.md)).

## Problemas do produto encontrados

Os três problemas abaixo foram achados na versão 2 e corrigidos no commit `3558f23` (PR #16), já em produção. A correção não muda os resultados deste experimento: os CSVs são idênticos, fora os tempos.

1. **`Mesa.nash()` errava quando o teto de preço atuava.** A busca olhava ±400 centavos em volta do meio da faixa. Exemplo: `Mesa("USD", 1, 0, 10**9, 100)` devolvia 5.000.450, quando o ótimo é 10.000.000. Agora o cálculo é exato.
2. **`preco_max_comprador` era lento.** Descia de um em um centavo, e uma mesa com teto de R$ 99.999,99 levava cerca de 0,9 s de CPU. Agora usa busca binária.
3. **A máscara não cobria todas as grafias.** Agora cobre, como descrito na seção "Privacidade do limite". O limite continua público pelo preço travado, por decisão de projeto.

## Limitações

- **LLM:** um modelo (`gpt-5-mini`), um par de estilos, uma rodada por caso e uma data. Não há intervalo de confiança entre repetições, e o comportamento pode mudar com outra versão do modelo. O texto bruto do modelo, antes da máscara, não foi guardado. Por isso, uma paráfrase do limite que a máscara deixasse passar não foi medida.
- **Coordenação:** o coordenador testado é o do Escritório, entre mesas. Coordenação entre agentes dentro de uma mesa não existe no produto e não foi testada. A porta para Python segue `office.ts`, mas não é o mesmo código.
- **Agentes simulados:** `aleatorio` e `adversario` são políticas programáticas. Testam o árbitro, não o comportamento de um LLM.
- **Casos:** sintéticos, com limites sorteados perto do canal direto. Não há dado de usuário real.
- **Medição de ganhos:** ganhos em centavos, com utilidade linear, sem custo de atraso por rodada.
- **Tempos:** medidos numa máquina local, sem rede, e variam entre execuções. Por isso não entram na comparação de reprodutibilidade.

## Revisão independente

Um revisor independente (subagente Claude sem acesso às conclusões prévias, só leitura e sem rede) revisou a versão 1 em 2026-12-03 e confirmou:

- a reprodutibilidade (0 diferenças fora dos tempos);
- os totais;
- a separação de 201 casos viáveis e 199 sem faixa;
- a ausência de acordo inválido, num fuzz próprio de 8.000 mesas.

As correções desta versão vêm dos achados dele:

- **Contagem de violações:** a versão 1 contava pela última mensagem de ajuste e subcontava. Agora conta pelo pedido bruto. O aleatório passou de 1.286 para 1.357, o mesmo número da contagem independente.
- **Vazamento:** o detector só via centavos e não enxergava a publicação do limite em R$ pelo preço ajustado.
- **Bases das médias:** não batiam com o cabeçalho. A razão ao Nash ignorava os sem acordo e 5 casos de produto zero.
- **Robustez:** a versão 1 citava cenários que não tinham sido exercitados, como revogação de credencial e resposta inválida.
- **Outros pontos:** o nome dos testes de `Fix1.t.sol` estava errado, e a variação da tarifa tinha a causa errada.
- **Adversário:** era fraco demais e passou a incluir saídas exóticas e texto que não é JSON.

## Pendências que exigem aprovação humana

1. **Repetições e outros estilos no modo `ia`.** Ao custo medido de US$ 0,0023 por mesa, 3 repetições dos 400 casos nos 9 pares de estilo custariam cerca de US$ 25. Isso passa da aprovação desta rodada.
2. **Decidir sobre o limite público.** Os dados do LLM mostram que travar o lance no limite transfere ganho para o outro lado. Uma alternativa seria recusar o lance em vez de travá-lo, mas isso muda o comportamento da mesa e exige decisão de produto.
3. **Validação com pessoas reais** ([protocolo](../docs/validacao-usabilidade.md)). Nenhum resultado com usuários existe.

## Reprodução

Na pasta `apps/api/`, com o ambiente da API (Python 3.12 e `requirements.txt`):

```
python experimentos/avaliacao_multiagentes.py --casos 400 --semente 20261203 --saida experimentos/resultados/multiagentes
python experimentos/avaliacao_coordenacao.py --equipes 300 --saida experimentos/resultados/coordenacao
python -m pytest -q tests/test_experimento_multiagentes.py tests/test_experimento_coordenacao.py tests/test_negociacao.py
```

Os dois experimentos com LLM exigem `OPENAI_API_KEY` no ambiente e gastam créditos. Sem a chave, os scripts saem com código 2 sem chamar nada. Cada um para antes de passar do orçamento `--parada-usd`:

```
python experimentos/avaliacao_llm.py --casos 400 --parada-usd 1.90 --saida experimentos/resultados/llm
python experimentos/avaliacao_coordenacao.py --modo ia --equipes 100 --parada-usd 0.85 --saida experimentos/resultados/coordenacao-ia
```

O LLM não é determinístico. Uma nova execução dá números próximos, mas não iguais.

| Arquivo | Conteúdo |
|---|---|
| [`avaliacao_multiagentes.py`](../apps/api/experimentos/avaliacao_multiagentes.py) | geração dos casos, políticas, classificação dos pedidos brutos, métricas e robustez |
| [`resultados/multiagentes/`](../apps/api/experimentos/resultados/multiagentes/) | `bruto.csv` (um registro por caso e método), `resumo.csv` e `config.json` |
| [`test_experimento_multiagentes.py`](../apps/api/tests/test_experimento_multiagentes.py) | classificação, detector de vazamento, reprodutibilidade, nenhuma violação aceita, fallback da regra |
| [`avaliacao_llm.py`](../apps/api/experimentos/avaliacao_llm.py) e [`resultados/llm/`](../apps/api/experimentos/resultados/llm/) | modo `ia` nos 400 casos, com contagem de chamadas e custo; `bruto.csv`, `resumo.csv` e `config.json` (modelo, preços, gasto, duração) |
| [`avaliacao_coordenacao.py`](../apps/api/experimentos/avaliacao_coordenacao.py), [`resultados/coordenacao/`](../apps/api/experimentos/resultados/coordenacao/) e [`resultados/coordenacao-ia/`](../apps/api/experimentos/resultados/coordenacao-ia/) | equipes, os três métodos, referência e resumo, em modo regra e em modo `ia` |
| [`test_experimento_coordenacao.py`](../apps/api/tests/test_experimento_coordenacao.py) | teto respeitado, conta da referência, reprodutibilidade, saída sem chave e contagem de custo |
