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
| `marketGovernance` | `3d5b2458` (market) | artefato de modelo | `Market.t.sol:912`: `setAssetListed(address(0), true)` reverte com `InvalidAsset(0)`; imutável conferido na Sepolia | expor o hash canônico do runtime no `MarketReference` e exigir na regra `currencyCodeHash() == canonical` **e** `runtimeCodeHash(0) != canonical`, como a SEC-1 já faz (`SettlementScene.spec:180-181`) |
| `wellFormedOffer` (passo `postOffer`) | `3d5b2458` (market) | artefato de modelo, mesma raiz | listar `address(0)` é inalcançável (mesmo teste); `postOffer` exige listagem | invariante auxiliar `!isListed(0)` com as mesmas duas restrições de hash, usada como `requireInvariant` |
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
5. Saldos, allowances, supply, status e `termsHash` são lidos depois. As asserções de rollback (linhas 146 e 155) não são avaliadas neste contraexemplo (os valores `postP` aparecem como não usados), e a regra só relata a primeira asserção violada.

**Evidência mais forte: os `satisfy` da regra são insatisfatíveis.** No mesmo job, os dois `satisfy` (linhas 157 e 158, `control && reverted && second` e `... && third`) saem "Violated (unsat)". Nenhuma execução do Prover tem a testemunha de falha verdadeira. Por isso a regra não passa como está escrita, e o contraexemplo é sistemático, não um caso isolado. A rodada Prover-2 já registrava isso (`round-prover-2.md`).

**Classe: artefato de especificação/harness.** A falha foi injetada e o aceite reverteu. Quem falhou foi a testemunha da perna: falta só a chamada `record(4)` do frame mais interno, o que reverte. Ghosts persistentes sobrevivem ao revert no rastro: `assetDelivered` continua verdadeiro depois do revert externo (passo [28.0]). Então o mecanismo não é "toda escrita dentro de um frame revertido some". Não determinamos por que o Prover omite essa chamada; fica como hipótese.

Como contexto, e não como causa: na EVM, uma escrita de armazenamento num frame revertido é desfeita (`test_ObserverStoreInsideRevertedFrameIsUndone`). A regra usa ghost persistente, então esse teste não explica o contraexemplo.

**Contraparte concreta da propriedade de rollback (não é reprodução do contraexemplo):** `contracts/test/LateFailureCounterexample.t.sol` usa a tarifa de 200 bps, bruto 100 e tarifa 2, valores fixos de `openFundedOrder` na spec (linhas 100–110) e não escolhidos pelo contraexemplo. Usa a moeda real com `vm.mockCallRevert` (calldata exato: se não casasse, o aceite passaria e o teste falharia), e não o `FaultPayment` nem a testemunha. Também não verifica que a perna do ativo correu antes da falha; isso depende da ordem das chamadas. Os testes falham a perna de pagamento (`failAt = 2`) e a de tarifa (`failAt = 3`). Em ambos os casos, o aceite reverte, e saldos, supply, allowances, status de oferta e proposta e `termsHash` ficam iguais aos de antes. Depois de limpar a falha, o mesmo aceite executa.

Uma observação sobre a ferramenta: o `vm.recordLogs` do EDR inclui eventos emitidos dentro do frame revertido, que na EVM são descartados. Por isso o teste verifica o estado e não os logs.

## `marketGovernance`

**Valores:** `e.msg.sender = 0x226`, com `MARKET_ADMIN_ROLE` e sem `FEE_ADMIN_ROLE`; `target = 0x0`; `listed = true`. A referência `MarketReference.listable(...)` devolve `false`, mas `setAssetListed(0x0, true)` não reverte, e a asserção `listingSet <=> admin && (!listed || eligible)` falha.

**O que aparece no rastro:**

1. O imutável `currencyCodeHash` vale `0xff…ff`. A regra parte de um estado arbitrário, então o construtor não restringe esse valor.
2. `_checkListable(0x0)` passa pela checagem `a.codehash != currencyCodeHash`. O Prover não liga o `codehash` de um endereço sem código ao imutável, e o contraexemplo iguala os dois.
3. As chamadas seguintes ao endereço sem código (`currencyCode`, `identity`, `decimals`, `balanceOf`) caem no caso padrão do `DISPATCHER(false)`, que só havoca o valor de retorno.

**Classe: artefato de modelo.** No contrato, `currencyCodeHash = keccak256(type(TokenizedCurrency).runtimeCode)` é fixado no construtor. O `codehash` de `address(0)` é 0 ou `keccak256("")`, e não pode coincidir sem uma pré-imagem de keccak. Além disso, uma chamada de alto nível a um endereço sem código reverte na decodificação do retorno. `Market.t.sol:912` confirma: listar `address(0)` reverte com `InvalidAsset(address(0))`.

**A correção precisa de duas restrições.** No rastro, o `codehash` de `0x0` também é livre (passo [17.0.7.0], leitura de `'0x0'` igual a `MAX_UINT256`). Exigir só `currencyCodeHash() == canonical` deixa o Prover escolher `codehash(0) == canonical`. A regra SEC-1 já usa as duas (`SettlementScene.spec:180-181`).

**Na Sepolia:** lido com `eth_getCode` nas posições de `immutableReferences` do artefato, o imutável `currencyCodeHash` do `SecondaryMarket` (AST 51040) vale `0xf1c7c924…ec0f9135`. É o keccak do runtime do BRL na cadeia e do `deployedBytecode` local do `TokenizedCurrency`. O outro imutável (AST 51038) é o endereço do BRL. O valor `0xff…ff` do contraexemplo não ocorre na implantação. A leitura foi feita na revisão, com script fora do repositório, e repetida por nós com o mesmo resultado.

## `wellFormedOffer`, passo de `postOffer`

**Valores:** `postOffer(asset = 0x0, quantity = 1, askPrice = 18, expiry = 13)` devolve a oferta 15. O pré-estado traz `isListed[0x0] == true`, e a oferta resultante tem `asset == 0`.

**Classe: artefato de modelo, com a mesma raiz.** O pré-estado só é alcançável se `setAssetListed(0x0, true)` tiver sucesso, o que não acontece na EVM (seção anterior). O invariante precisa de um invariante auxiliar `!isListed(0)`. Esse auxiliar só se prova depois de restringir o imutável e o `codehash(0)`, como no caso de `marketGovernance`. Há uma segunda barreira na EVM: `postOffer` chama `_gross`, que chama `asset.decimals()`; em `address(0)` a chamada reverte por retorno vazio, enquanto no contraexemplo ela é havocada (passo [6.0.17.0] de `rule_output_279`).

## `attestationChecks` e `coverageViewMatchesSnapshot`

**Valores de `attestationChecks`:** destino `SupplyOnlySubject`, `redeemedMark = 144`. No rastro, `_checkRedeemedMark` chama `totalRedeemed()`, que o summary `redeemedAt(calledContract)` transforma em leitura livre (`2^255 + 1`). A submissão passa, enquanto a referência CVL usa contador 0 para esse destino.

**Classe: artefato de modelo.** A sobreaproximação está documentada no próprio spec: o getter ausente é modelado como leitura livre porque o `revert` dentro do summary cortava o caminho do `try/catch`. Na EVM, a chamada reverte, o `catch {}` mantém `current = 0`, e qualquer marca positiva é rejeitada.

No contraexemplo de `coverageViewMatchesSnapshot`, os campos que divergem são `minCoverageBps` (10008 no rastro, contra 10000 na referência) e a reserva efetiva (4 contra 5, porque a leitura livre de `totalRedeemed` devolve 1, segundo a leitura da revisão).

`contracts/test/SupplyOnlyFallback.t.sol` confirma o comportamento com um token que só expõe `totalSupply`:

- marcas positivas são rejeitadas com `FutureRedeemedMark(mark, 0)` (fuzz com 1.000 execuções em `[1, 2^256 − 1]`; que **toda** marca positiva é rejeitada vem da leitura de `ReserveOracle.sol:260`, não do teste);
- com marca 0, a atestação é aceita, e `coverageOf` devolve `minCoverageBps = 10000` e reserva efetiva igual à atestada (8), os dois campos do contraexemplo; reserva 8 cobre supply 8 (exigido 8) e não cobre supply 9 (exigido 9).

A afirmação da rodada Prover-2 ("contraexemplo por sobreaproximação") está confirmada no rastro e no teste.

## `require` redundante na conservação da moeda (`currency4`, `e1a8e656`)

As asserções passam. A sanidade `require_not_redundant` acusa três classes de premissa (contagem nas linhas `Verified` de `Reports/Results.txt` do job):

1. **A hipótese de indução do próprio invariante** (`require_not_redundant_precondition__N`, com `N` na linha da declaração), só em quatro invariantes e só nestes métodos:
   - `activeRawLockPreserved` (`CompliantToken.spec`, 435) e `individualBalanceFitsSupply` (118), em `issue`, `redeem`, `transfer` e `transferFrom`;
   - `wellFormedPolicy` (146), em `setPolicy`;
   - `coverageParameterRange` (`TokenizedCurrency.spec`, 46), em `setMinCoverage`.

   Em `setPolicy` e `setMinCoverage`, o método reescreve ou valida o valor inteiro. Em 435 e 118, os blocos `preserved` já assumem o mesmo invariante ou invariantes que o implicam (`supplyEqualsTrackedSum` com `balanceHookMatchesStorage`), então outras premissas cobrem a pré-condição.
2. **`requireInvariant` dentro de blocos `preserved`:** `CompliantToken.spec` linhas 123, 125, 129, 131 e 134–136 (`individualBalanceFitsSupply`) e 440, 447, 453, 458 e 459 (`activeRawLockPreserved`).
3. **Os `init_state axiom` dos ghosts** `sumBalances`, `minted`, `burned` e `balanceBook` (`CompliantToken.spec`, linhas 36–48, coluna 21). Os axiomas não são necessários em algumas subchecagens.

Nos outros seis invariantes, `supplyEqualsAllBalances` (65), `supplyEqualsTrackedSum` (90), `supplyEqualsNetIssuance` (111), `balanceHookMatchesStorage` (115), `redeemedEqualsBurned` (50) e `onlyRootAdministersRoles` (`AccessControl.spec`, 9), toda checagem de redundância da hipótese de indução sai Violated: a premissa é necessária. Todos os passos de indução desses seis passam, e a única falha de sanidade deles é a base ("Induction base: After the constructor"), da classe 3.

Em nenhuma das três classes a sanidade aponta uma premissa que esconda uma violação. Nesta versão do Prover, a checagem troca o `require` por `require true` e verifica a regra de novo (passo "require true" em `rule_output_31` do settlement): "Verified" quer dizer que a premissa é dispensável, o que nunca torna a prova insegura. Pelo critério fixado na rodada (VERIFIED **e** sanidade aprovada), essas regras continuam fora da contagem. Reclassificá-las exige decisão humana sobre o critério e uma revisão independente.

## Correspondência com o bytecode da Sepolia

Comando, na pasta `contracts/`:

```
node scripts/check-sepolia-bytecode.mjs --out ../verification/sepolia-bytecode.json
```

O script só faz leituras: `eth_chainId` e `eth_getCode` no RPC público `ethereum-sepolia-rpc.publicnode.com`, sem chave e sem transação. Resultado em 2026-12-03:

- **Na cadeia:** as oito implantações do Ignition (IdentityRegistry, ReserveOracle, BRL, EUR, GBP, USD, RestrictedShare e SecondaryMarket) têm runtime igual ao artefato quando se mascaram as referências imutáveis (7 no oráculo, 16 no mercado). A cauda CBOR de metadados também é igual.
- **Fontes:** os seis fontes de `contracts/src` no build-info do deploy são idênticos aos atuais, exceto por fim de linha (CRLF/LF), e os 26 fontes da OpenZeppelin 5.6.1 também. O último commit em `contracts/src` é `5e4918e` (FIX-1), anterior ao commit do deploy (`54bb4cd`).
- **Compilação limpa:** um `hardhat build` gera `deployedBytecode` byte a byte igual ao dos artefatos do deploy.
- Estas duas conferências foram feitas à mão, sem comando versionado; a revisão independente repetiu as duas com o mesmo resultado.
- **Configuração:** o deploy usa solc 0.8.28+commit.7893614a, otimizador com 200 runs e EVM cancun (build-info). As `.conf` da Certora usam `"solc": "solc"`, resolvido pelo PATH, com `solc_optimize 200` e sem `solc_evm_version`. As saídas baixadas dos jobs não registram a versão do solc. A versão 0.8.28 vem da asserção de `check-local.ps1` (linhas 34–36) e da rodada Prover-2, e cancun é o padrão do 0.8.28. Fixar o binário e a EVM nas `.conf` fica pendente.

**Limites:**

- O Prover compila cada cena junto com o harness, então a correspondência é de fonte e configuração. Não houve comparação byte a byte com o bytecode interno do Prover.
- Dos valores dos imutáveis na cadeia, só os dois do `SecondaryMarket` (hash canônico e endereço do BRL) foram conferidos, na seção de `marketGovernance`. Os demais (sete no oráculo, outros no mercado) não foram conferidos contra os parâmetros do deploy.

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

## Revisão independente (2026-12-03)

Um revisor independente (agente separado, sem acesso às conclusões fora dos arquivos) releu os rastros, as saídas dos jobs, os testes e o script da Sepolia. Ele confirmou a conclusão principal: nenhum dos cinco contraexemplos mostra defeito no contrato. Confirmou também os valores dos contraexemplos, os ids dos jobs, as linhas citadas (sem mudança de spec, harness, conf ou `contracts/src` desde os commits dos jobs), os 199 testes e o 8/8 da Sepolia. O que ele apontou e foi corrigido aqui, depois de conferido nas saídas:

- a lista de premissas redundantes estava errada (10 invariantes em vez de 4) e faltava a classe dos `requireInvariant` em blocos `preserved`;
- a correção proposta para `marketGovernance` e `wellFormedOffer` precisava também de `runtimeCodeHash(0) != canonical`;
- a narrativa de `lateFailureRollsBack` omitia os `satisfy` insatisfatíveis e apresentava o teste concreto como reprodução;
- o teste do oráculo só olhava `covered`; agora verifica `minCoverageBps` e a reserva efetiva;
- a configuração do compilador da Certora não tinha evidência nas saídas dos jobs;
- duas frases de `numeros-banca.md` diziam mais do que as evidências (corrigidas lá).

Não houve revisão por Codex nem por pessoa.
