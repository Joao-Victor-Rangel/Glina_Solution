# Contraexemplos do Prover: triagem final (2026-12-03)

Esta triagem analisa os contraexemplos da [rodada Prover-2](round-prover-2.md) a partir das saídas já baixadas dos jobs. Nenhum job novo foi submetido. A franquia gratuita de dezembro não foi confirmada, e o orçamento autorizado é R$ 0,00. A contagem não muda: **94 de 161 regras e invariantes provados e 6 de 8 mutantes mortos**. Uma regra com contraexemplo continua sem prova, mesmo quando o contraexemplo vem do modelo.

Cada contraexemplo foi lido no `callTrace` de `Reports/treeView/rule_output_N.json` e confrontado com o código e com um teste concreto. Cada um recebeu uma de três classes:

- **defeito real:** o comportamento também ocorre na EVM;
- **artefato de modelo:** o estado ou o valor só existe na abstração do Prover;
- **artefato de especificação/harness:** o instrumento de observação da regra falha, mas a propriedade do contrato vale.

## Resumo

| Regra | Job | Classe | Evidência concreta | Correção proposta (não executada) |
|---|---|---|---|---|
| `lateFailureRollsBack` | `9f1cf362` (settlement) | artefato de especificação/harness | `LateFailureCounterexample.t.sol` (3 testes) e `testFuzz_RollbackAfterPaymentTokenFailure` (1.000 execuções) | tirar a testemunha `paymentFailed`/`feeFailed` do frame revertido: identificar a perna pelo `failAt` configurado e pelo `lastReverted` |
| `marketGovernance` | `3d5b2458` (market) | artefato de modelo | `Market.t.sol:912`: `setAssetListed(address(0), true)` reverte com `InvalidAsset(0)` | expor o hash canônico do runtime no `MarketReference` e exigir `currencyCodeHash() == canonical` na regra |
| `wellFormedOffer` (passo `postOffer`) | `3d5b2458` (market) | artefato de modelo, mesma raiz | listar `address(0)` é inalcançável (mesmo teste); `postOffer` exige listagem | invariante auxiliar `!isListed(0)` com a mesma restrição de hash, usada como `requireInvariant` |
| `attestationChecks` | `467ee5f1` (oracle) | artefato de modelo (sobreaproximação declarada) | `SupplyOnlyFallback.t.sol` (2 testes, 1.000 execuções no fuzz) | summary que distinga revert de valor (por exemplo, ghost `hasCounter[target]` com ramo de revert capturável) |
| `coverageViewMatchesSnapshot` | `467ee5f1` (oracle) | artefato de modelo, mesma raiz | `test_MissingGettersUseCatchDefaults` | a mesma correção do summary |

Nenhum dos cinco contraexemplos revelou defeito no contrato.

## `lateFailureRollsBack`

**Valores do contraexemplo:** `failAt = 2`, `control = true`, `reverted = true`, `second = false`, `third = false`. A asserção violada é `control => reverted && (failAt == 2 ? second : third)` (linha 144 da `SettlementScene.spec`).

**O que aparece no rastro:**

1. Na chamada de controle (`failAt = 0`), `SettlementTrace.record` grava os pontos 1, 2 e 3. Os ghosts `assetDelivered`, `paymentDelivered` e `feeDelivered` ficam verdadeiros.
2. Na segunda chamada (`failAt = 2`), a perna do ativo grava o ponto 1.
3. Em seguida, `FaultPayment.transferFrom` lê `_failAt` e `_nextLeg`, avalia o `if (leg == _failAt)` e reverte. A causa apontada é a linha 119 do harness, com `0x2 == failAt`.
4. O rastro não mostra a chamada `trace.record(4)` dentro desse ramo, e o ghost persistente `paymentFailed` termina `false`.
5. Saldos, allowances, supply, status e `termsHash` são lidos depois. As asserções de rollback (linhas 146 e 155) não aparecem como violadas neste contraexemplo, mas a regra só relata a primeira asserção violada.

**Classe: artefato de especificação/harness.** A falha foi injetada e o aceite reverteu. Quem falhou foi a testemunha da perna, porque ela depende de uma escrita feita dentro de um frame que reverte logo depois.

- **Na EVM:** essa escrita é desfeita junto com o frame (`test_ObserverStoreInsideRevertedFrameIsUndone`). O comentário do harness ("Solidity cannot remove its store") só vale para o ghost persistente.
- **No Prover:** o rastro não registra a chamada. Não determinamos se o motivo é uma poda de caminho que termina em revert ou outra regra do modelo. Fica como hipótese.

**Contraparte concreta:** `contracts/test/LateFailureCounterexample.t.sol` usa os parâmetros do contraexemplo: tarifa de 200 bps, bruto 100 e tarifa 2. Os testes falham a perna de pagamento (`failAt = 2`) e a de tarifa (`failAt = 3`). Em ambos os casos, o aceite reverte, e saldos, supply, allowances, status de oferta e proposta e `termsHash` ficam iguais aos de antes. Depois de limpar a falha, o mesmo aceite executa.

Uma observação sobre a ferramenta: o `vm.recordLogs` do EDR inclui eventos emitidos dentro do frame revertido, que na EVM são descartados. Por isso o teste verifica o estado e não os logs.

## `marketGovernance`

**Valores:** `e.msg.sender = 0x226`, com `MARKET_ADMIN_ROLE` e sem `FEE_ADMIN_ROLE`; `target = 0x0`; `listed = true`. A referência `MarketReference.listable(...)` devolve `false`, mas `setAssetListed(0x0, true)` não reverte, e a asserção `listingSet <=> admin && (!listed || eligible)` falha.

**O que aparece no rastro:**

1. O imutável `currencyCodeHash` vale `0xff…ff`. A regra parte de um estado arbitrário, então o construtor não restringe esse valor.
2. `_checkListable(0x0)` passa pela checagem `a.codehash != currencyCodeHash`. O Prover não liga o `codehash` de um endereço sem código ao imutável, e o contraexemplo iguala os dois.
3. As chamadas seguintes ao endereço sem código (`currencyCode`, `identity`, `decimals`, `balanceOf`) caem no caso padrão do `DISPATCHER(false)`, que só havoca o valor de retorno.

**Classe: artefato de modelo.** No contrato, `currencyCodeHash = keccak256(type(TokenizedCurrency).runtimeCode)` é fixado no construtor. O `codehash` de `address(0)` é 0 ou `keccak256("")`, e não pode coincidir. Além disso, uma chamada de alto nível a um endereço sem código reverte na decodificação do retorno. `Market.t.sol:912` confirma: listar `address(0)` reverte com `InvalidAsset(address(0))`.

## `wellFormedOffer`, passo de `postOffer`

**Valores:** `postOffer(asset = 0x0, quantity = 1, askPrice = 18, expiry = 13)` devolve a oferta 15. O pré-estado traz `isListed[0x0] == true`, e a oferta resultante tem `asset == 0`.

**Classe: artefato de modelo, com a mesma raiz.** O pré-estado só é alcançável se `setAssetListed(0x0, true)` tiver sucesso, o que não acontece na EVM (seção anterior). O invariante precisa de um invariante auxiliar `!isListed(0)`. Esse auxiliar só se prova depois de restringir o imutável, como no caso de `marketGovernance`.

## `attestationChecks` e `coverageViewMatchesSnapshot`

**Valores de `attestationChecks`:** destino `SupplyOnlySubject`, `redeemedMark = 144`. No rastro, `_checkRedeemedMark` chama `totalRedeemed()`, que o summary `redeemedAt(calledContract)` transforma em leitura livre (`2^255 + 1`). A submissão passa, enquanto a referência CVL usa contador 0 para esse destino.

**Classe: artefato de modelo.** A sobreaproximação está documentada no próprio spec: o getter ausente é modelado como leitura livre porque o `revert` dentro do summary cortava o caminho do `try/catch`. Na EVM, a chamada reverte, o `catch {}` mantém `current = 0`, e qualquer marca positiva é rejeitada.

`contracts/test/SupplyOnlyFallback.t.sol` confirma o comportamento com um token que só expõe `totalSupply`:

- toda marca em `[1, 2^256 − 1]` é rejeitada com `FutureRedeemedMark(mark, 0)`;
- com marca 0, a atestação é aceita, e a cobertura usa `k = 10000`: reserva 8 cobre supply 8 e não cobre supply 9.

A afirmação da rodada Prover-2 ("contraexemplo por sobreaproximação") está confirmada no rastro e no teste.

## `require` redundante na conservação da moeda (`currency4`, `e1a8e656`)

As asserções passam. A sanidade `require_not_redundant` acusa duas classes de premissa:

1. **A hipótese de indução do próprio invariante** (`require_not_redundant_precondition__N`). Os números `N` apontam para a linha da declaração:
   - em `CompliantToken.spec`: `supplyEqualsAllBalances` (65), `supplyEqualsTrackedSum` (90), `supplyEqualsNetIssuance` (111), `balanceHookMatchesStorage` (115), `individualBalanceFitsSupply` (118), `wellFormedPolicy` (146) e `activeRawLockPreserved` (435);
   - em `TokenizedCurrency.spec`: `coverageParameterRange` (46) e `redeemedEqualsBurned` (50);
   - em `AccessControl.spec`: `onlyRootAdministersRoles` (9).

   Nesses métodos, a propriedade vale no pós-estado sem precisar valer no pré-estado. Exemplos são `setMinCoverage`, que reverte fora da faixa, e os caminhos que reescrevem o valor por inteiro.
2. **Os `init_state axiom` dos ghosts** `sumBalances`, `minted`, `burned` e `balanceBook` (`CompliantToken.spec`, linhas 36–48, coluna 21). Os axiomas não são necessários em algumas subchecagens.

Em nenhuma das duas classes a sanidade aponta uma premissa que esconda uma violação: o aviso é de que a premissa é dispensável. Pelo critério fixado na rodada (VERIFIED **e** sanidade aprovada), essas regras continuam fora da contagem. Reclassificá-las exige decisão humana sobre o critério e uma revisão independente.

## Correspondência com o bytecode da Sepolia

Comando, na pasta `contracts/`:

```
node scripts/check-sepolia-bytecode.mjs --out ../verification/sepolia-bytecode.json
```

O script só faz leituras: `eth_chainId` e `eth_getCode` no RPC público `ethereum-sepolia-rpc.publicnode.com`, sem chave e sem transação. Resultado em 2026-12-03:

- **Na cadeia:** as oito implantações do Ignition (IdentityRegistry, ReserveOracle, BRL, EUR, GBP, USD, RestrictedShare e SecondaryMarket) têm runtime igual ao artefato quando se mascaram as referências imutáveis (7 no oráculo, 16 no mercado). A cauda CBOR de metadados também é igual.
- **Fontes:** os seis fontes de `contracts/src` no build-info do deploy são idênticos aos atuais, exceto por fim de linha (CRLF/LF), e os 26 fontes da OpenZeppelin 5.6.1 também. O último commit em `contracts/src` é `5e4918e` (FIX-1), anterior aos registros do deploy.
- **Compilação limpa:** um `hardhat build` gera `deployedBytecode` byte a byte igual ao dos artefatos do deploy.
- **Configuração:** as cenas Certora usam solc 0.8.28 com `solc_optimize 200` e a OpenZeppelin 5.6.1, a mesma configuração do deploy (otimizador com 200 runs, EVM cancun, padrão do 0.8.28).

**Limites:**

- O Prover compila cada cena junto com o harness, então a correspondência é de fonte e configuração. Não houve comparação byte a byte com o bytecode interno do Prover.
- Os valores dos imutáveis na cadeia (endereços ligados, hashes) não foram conferidos contra os parâmetros do deploy.

## O que continua sem prova

Não houve job novo. Continuam sem prova no Prover:

- lastro na emissão (`issueUsesLiveCoverage` e `reserveStatusMatchesSnapshot`, em timeout);
- atomicidade do aceite (`acceptIsAtomic`, em timeout);
- rollback de falha tardia (artefato de especificação);
- `attestationChecks` (artefato de modelo);
- `marketGovernance` e `wellFormedOffer` (artefato de modelo);
- os invariantes de conservação na moeda (sanidade).

As correções da coluna "Correção proposta" e a decomposição das regras em timeout ficam pendentes. Dependem de franquia gratuita confirmada ou de autorização de custo. Os mutantes `sem-cobertura` e `sem-perna-tarifa` só voltam a rodar depois que as regras-alvo estiverem provadas.

## Reprodução

Na pasta `contracts/`:

```
npx hardhat test solidity test/LateFailureCounterexample.t.sol
npx hardhat test solidity test/SupplyOnlyFallback.t.sol
npx hardhat test solidity test/SettlementRollback.t.sol
node scripts/check-sepolia-bytecode.mjs
```

Para os rastros, baixe as saídas dos jobs `9f1cf362`, `3d5b2458`, `467ee5f1` e `e1a8e656` e leia `Reports/treeView/rule_output_N.json`. O índice de cada arquivo está em `treeViewPath`. Os arquivos lidos foram:

- `rule_output_29` (settlement, `lateFailureRollsBack`);
- `rule_output_19` (market, `marketGovernance`);
- `rule_output_279` (market, `wellFormedOffer`/`postOffer`);
- `rule_output_12` e `rule_output_5` (oracle, `attestationChecks` e `coverageViewMatchesSnapshot`).

Uma revisão adversarial independente (Codex ou outro revisor) desta triagem **não foi feita** e fica pendente.
