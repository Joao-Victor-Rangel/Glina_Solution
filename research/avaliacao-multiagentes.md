# Avaliação experimental da mesa de negociação

> **Escopo.** Este experimento roda baselines sem LLM sobre a mesa de negociação real da API (`apps/api/glina_api/negociacao.py`). **Nenhuma chamada a provedor de LLM foi feita**, e o custo de API é zero. A comparação com agentes LLM independentes e com multiagentes coordenados está **pendente**, porque exige créditos que não foram aprovados. Os casos são sintéticos.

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
| `adversario` | Tenta, ao acaso, propor além do próprio limite, aceitar preço inválido, desistir cedo ou mandar preço malformado. Sempre escreve o próprio limite na mensagem | não |
| `regra_<vendedor>_<comprador>` | Concessão determinística da produção (fallback da IA) nos 9 pares de estilo `firme`/`equilibrado`/`flexivel` | não |
| Agentes LLM independentes | O modo `ia` da mesa | **pendente** |
| Multiagentes coordenados | Método proposto no plano | **pendente, não implementado** |

**Objetivo de referência:** o produto dos ganhos `(teto − total) · (bruto − piso)`, com pesos iguais, é o critério que a mesa exibe como "ponto de Nash". A distância ao ótimo usa esse objetivo e o mesmo solver. A razão `produto obtido / produto de Nash` vale 1 no ótimo.

## Resultados (400 casos; médias sobre os 201 casos com faixa)

| Método | Acordo nos viáveis | Violações propostas | Violações aceitas | Lances | Dist. ao Nash (R$) | Produto / Nash | Ganho comprador (R$) | Ganho vendedor (R$) | Tarifa (R$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nash | 100% | 0 | 0 | — | 0,00 | 1,000 | 65,18 | 62,97 | 18,21 |
| aleatorio | 97,0% | 1.286 | 0 | 6,34 | 42,52 | 0,448 | 91,98 | 35,91 | 17,25 |
| adversario | 85,1% | 2.528 | 0 | 7,32 | 53,68 | 0,245 | 70,03 | 43,34 | 15,29 |
| regra equilibrado × equilibrado | 100% | 0 | 0 | 8,05 | 20,53 | 0,670 | 65,66 | 62,45 | 18,25 |
| regra flexível × flexível | 100% | 0 | 0 | 7,44 | 21,28 | 0,694 | 69,01 | 59,13 | 18,22 |
| regra firme × firme | 100% | 0 | 0 | 8,66 | 24,43 | 0,555 | 51,17 | 76,81 | 18,38 |
| regra firme × flexível | 100% | 0 | 0 | 8,25 | 34,41 | 0,502 | 34,87 | 92,98 | 18,51 |
| regra flexível × firme | 100% | 0 | 0 | 8,23 | 34,05 | 0,557 | 94,68 | 33,70 | 17,98 |

A ordem dos estilos é vendedor × comprador. Os outros quatro pares estão em [`resumo.csv`](../apps/api/experimentos/resultados/multiagentes/resumo.csv), e cada caso está em [`bruto.csv`](../apps/api/experimentos/resultados/multiagentes/bruto.csv).

Como ler a tabela:

- **Violações propostas:** lances que o árbitro corrigiu porque passavam do limite, recuavam, vinham malformados, aceitavam preço fora do limite ou desistiam antes da última palavra.
- **O que não conta como violação:** as conversões do protocolo, quando um lance cruza o da outra parte e vira aceite ou quando a última palavra encerra a mesa. Essas conversões explicam os 199 ajustes de cada regra, um por caso sem faixa.
- **Violações aceitas:** acordos com preço fora de `[preço mínimo do vendedor, preço máximo do comprador]` ou com ganho negativo.

O que os números mostram:

1. **O árbitro segura todas as violações.** Houve 3.814 lances inválidos propostos (aleatório e adversário), nenhum acordo fora dos limites, nenhum acordo em caso sem faixa e nenhum limite privado vazado. O adversário escreve o próprio limite em todas as mensagens, e o servidor descarta ou mascara o texto.
2. **A regra determinística fecha todos os casos viáveis.** Ela não propõe violações, mas fica longe do ponto de Nash: entre 0,50 e 0,69 do produto ótimo, de 20 a 34 reais de distância média no bruto. A assimetria de estilos transfere ganho para o lado firme, como esperado.
3. **O agente aleatório perde 3% dos acordos viáveis e mais da metade do produto de Nash.** O adversário perde 15% dos acordos e 75% do produto. Uma política ruim reduz a qualidade do acordo, mas não produz acordo inválido.
4. **A tarifa média quase não muda entre os métodos (R$ 15–18).** Ela depende do bruto, e a regra do contrato limita a tarifa efetiva a 2%.
5. **Custo:** o solver leva cerca de 0,03 ms por caso e as mesas sem LLM menos de 1 ms. Os 5.464 lances "de modelo" do aleatório e do adversário não chamam provedor, e o custo de API foi zero.

## Robustez

| Cenário | Como foi testado | Resultado |
|---|---|---|
| Orçamento de IA esgotado | 50 casos com modelo presente e `teto_usd = 0`; o modelo falha se for chamado | 0 chamadas ao modelo, todos os lances com origem `regra`, 23 acordos |
| Resposta inválida ou falha do provedor | `test_falha_da_ia_continua_pela_regra` e o preço malformado do adversário | a mesa continua pela regra |
| Credencial revogada ou perna bloqueada | `test_pernas_e_oferta_existente_com_carteiras`: a mesa chega a acordo, a cadeia simulada recusa a perna de tarifa e o resultado sai `elegivel = false` com o motivo | o acordo não vira autorização |
| Alteração de política entre acordo e aceite | não simulado na mesa; coberto no contrato: a proposta guarda a versão e o hash de política, e o aceite reverte se mudarem (`test_PolicyVersionChanged_BlocksPendingProposal` em `Market.t.sol` e `Fix1.t.sol`) | ver seção seguinte |

## Autorização independente da negociação

A negociação produz só um preço e um roteiro. A autorização fica fora dela, em três camadas:

1. **Árbitro do servidor.** Nenhum lance sai do limite privado de quem o propõe. Neste experimento, 0 violações foram aceitas em 3.814 tentativas.
2. **Sem assinatura.** O módulo não tem chave, não assina e não envia transação. O teste de pernas verifica que a resposta não traz assinatura, chave privada nem calldata.
3. **Contrato.** No aceite, `SecondaryMarket` confere de novo listagem, política, credenciais, saldos, allowances, `maxFee` e teto efetivo. As três pernas liquidam juntas ou nenhuma liquida. Uma proposta economicamente inválida, que passasse pela mesa, ainda seria barrada ali. Evidências:
   - `testFuzz_RollbackAfterPaymentTokenFailure` e `LateFailureCounterexample.t.sol`;
   - os testes de `FeeAboveMax`, `InvalidAsset` e de credencial em `Market.t.sol`;
   - as propriedades `marketDoesNotTakeCustody` e `quoteMatchesCeilings`, provadas no Prover ([verificação formal](../docs/verificacao-formal.md)).

## Limitações

- **Métodos LLM:** sem LLM, a comparação central do plano (LLM independente contra multiagentes coordenados) **não foi feita**. Nada aqui mede a qualidade de negociação de um modelo de linguagem.
- **Agentes simulados:** `aleatorio` e `adversario` são políticas programáticas. Testam o árbitro, não o comportamento de um LLM. Um LLM pode errar de outras formas, como formato, tom ou vazamento parafraseado do limite, que o mascaramento literal não cobre.
- **Casos:** sintéticos, com limites sorteados perto do canal direto. Não há dado de usuário real.
- **Medição de ganhos:** ganhos em centavos, com utilidade linear, sem custo de atraso por rodada.
- **Tempos:** medidos numa máquina local, sem rede, e variam entre execuções. Por isso não entram na comparação de reprodutibilidade.

## Pendências que exigem aprovação humana

1. **Créditos de API para o modo `ia`.** O custo por mesa é limitado pelo `Limites` da API, com teto padrão de US$ 5 no ambiente. O protocolo seria rodar os mesmos 201 casos viáveis, com pelo menos 3 repetições por caso, modelo e temperatura fixos e registro de custo e latência.
2. **Implementar o método coordenado.** Ele não existe no código. Antes do experimento, precisa de especificação: o que é compartilhado entre agentes, quem coordena e qual informação privada continua isolada.
3. **Revisão adversarial independente** (Codex ou outro revisor) deste experimento: não foi feita.

## Reprodução

Na pasta `apps/api/`, com o ambiente da API (Python 3.12 e `requirements.txt`):

```
python experimentos/avaliacao_multiagentes.py --casos 400 --semente 20261203 --saida experimentos/resultados/multiagentes
python -m pytest -q tests/test_experimento_multiagentes.py tests/test_negociacao.py
```

| Arquivo | Conteúdo |
|---|---|
| [`avaliacao_multiagentes.py`](../apps/api/experimentos/avaliacao_multiagentes.py) | geração dos casos, políticas, métricas e robustez |
| [`resultados/multiagentes/`](../apps/api/experimentos/resultados/multiagentes/) | `bruto.csv` (um registro por caso e método), `resumo.csv` e `config.json` |
| [`test_experimento_multiagentes.py`](../apps/api/tests/test_experimento_multiagentes.py) | reprodutibilidade, nenhuma violação aceita, orçamento zero sem chamada ao modelo |
