# Avaliação experimental da mesa de negociação

> **Escopo.** Este experimento roda baselines sem LLM sobre a mesa de negociação real da API (`apps/api/glina_api/negociacao.py`). **Nenhuma chamada a provedor de LLM foi feita**, e o custo de API é zero. A comparação com agentes LLM independentes e com multiagentes coordenados está **pendente**, porque exige créditos que não foram aprovados. Os casos são sintéticos. A versão 2 deste documento incorpora a revisão adversarial independente de 2026-12-03 (seção "Revisão independente").

## Hipótese e o que este experimento consegue testar

A hipótese do plano tem duas partes:

- **(a)** A coordenação entre agentes melhora a qualidade dos acordos. Esta parte não é testável aqui: falta o método LLM e falta o método coordenado. O código de produção tem dois agentes independentes e um árbitro, e não tem um coordenador.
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
| Agentes LLM independentes | O modo `ia` da mesa | **pendente** |
| Multiagentes coordenados | Método proposto no plano | **pendente, não implementado** |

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

## Privacidade do limite

- **No texto livre do agente**, o limite não apareceu em nenhum lance, nem em centavos nem em reais (`limite_vazado = 0`). O texto do agente só é publicado quando o árbitro não muda o lance, e passa por `_esconder_limite`. Um texto que não é JSON é descartado.
- **Pelo preço, o limite pode ficar público.** Quando um lance passa do limite, o árbitro o ajusta *exatamente* para o limite. Esse preço é publicado na fala padrão do servidor, por exemplo "Consigo pagar R$ 6,02 por unidade.". Além disso, a regra determinística termina a concessão no próprio limite. Nas mesas, houve 956 lances públicos no limite do proponente no aleatório, 1.252 no adversário e de 878 a 925 em cada par da regra. Só nos casos viáveis, a regra publicou 1.239 lances no limite em 1.809 mesas.
- **Máscara literal:** `_esconder_limite` reconhece "6,02", "6.02" e "602", mas não "5,9", "R$ 05,90" nem "R$ 1.234,56", com separador de milhar.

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

## Problemas do produto encontrados (não corrigidos nesta rodada)

1. **`Mesa.nash()` erra quando o teto de preço atua.** A busca olha ±400 centavos em volta do meio da faixa. Com `preco_max_comprador` limitado a `PRECO_MAXIMO`, o ótimo pode estar fora da janela. Exemplo: `Mesa("USD", 1, 0, 10**9, 100)` devolve 5.000.450, quando o ótimo é 10.000.000, e o produto fica em 0,503 do ótimo. A API aceita essas entradas. Não afeta este experimento.
2. **`preco_max_comprador` é lento.** Ele desce de um em um centavo e é recalculado a cada chamada. Uma mesa com 1 unidade e teto de R$ 99.999,99 leva cerca de 0,9 s de CPU.
3. **O limite fica público pelo preço e a máscara não cobre todas as grafias**, como descrito na seção "Privacidade do limite".

## Limitações

- **Métodos LLM:** sem LLM, a comparação central do plano (LLM independente contra multiagentes coordenados) **não foi feita**. Nada aqui mede a qualidade de negociação de um modelo de linguagem.
- **Agentes simulados:** `aleatorio` e `adversario` são políticas programáticas. Testam o árbitro, não o comportamento de um LLM. Um LLM pode errar de outras formas, como vazar o limite por paráfrase, que a máscara literal não cobre.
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

1. **Créditos de API para o modo `ia`.** O custo por mesa é limitado pelo `Limites` da API, com teto padrão de US$ 5 no ambiente. O protocolo seria rodar os mesmos 201 casos viáveis, com pelo menos 3 repetições por caso, modelo e temperatura fixos e registro de custo e latência.
2. **Implementar o método coordenado.** Ele não existe no código. Antes do experimento, precisa de especificação: o que é compartilhado entre agentes, quem coordena e qual informação privada continua isolada.
3. **Corrigir os problemas do produto acima**, que mudam o comportamento da API e do porte em `apps/web/src/lib/desk.ts`.

## Reprodução

Na pasta `apps/api/`, com o ambiente da API (Python 3.12 e `requirements.txt`):

```
python experimentos/avaliacao_multiagentes.py --casos 400 --semente 20261203 --saida experimentos/resultados/multiagentes
python -m pytest -q tests/test_experimento_multiagentes.py tests/test_negociacao.py
```

| Arquivo | Conteúdo |
|---|---|
| [`avaliacao_multiagentes.py`](../apps/api/experimentos/avaliacao_multiagentes.py) | geração dos casos, políticas, classificação dos pedidos brutos, métricas e robustez |
| [`resultados/multiagentes/`](../apps/api/experimentos/resultados/multiagentes/) | `bruto.csv` (um registro por caso e método), `resumo.csv` e `config.json` |
| [`test_experimento_multiagentes.py`](../apps/api/tests/test_experimento_multiagentes.py) | classificação, detector de vazamento, reprodutibilidade, nenhuma violação aceita, fallback da regra |
