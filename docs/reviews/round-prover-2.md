# Rodada Prover-2: especificações reforçadas (2026-11-29)

Segunda rodada no Certora Prover clássico, no mesmo dia da [rodada Prover-1](round-prover-1.md). O objetivo foi tratar as causas dos resultados não provados da primeira rodada sem enfraquecer propriedades e sem hipóteses otimistas. Usamos a mesma franquia gratuita, com saldo pré-pago zero, e todos os jobs registraram `0 billed`. Não usamos AutoProver, AutoFuzzer nem AI Auditor. Este documento traz só o que os relatórios oficiais mostram. [Cenas e hipóteses](../../verification/certora/README.md) · [Matriz de evidências](../../verification/matriz-evidencias.md) · [Ordem de submissão](../../verification/certora/ordem-prover.md)

## Ambiente

É o mesmo da rodada Prover-1: certora-cli 8.20.3, Prover 8.20.3 no servidor, solc 0.8.28 com otimizador 200, OpenZeppelin Contracts 5.6.1 e JDK 21 para o typechecker local. Cada job reservou 120 minutos gratuitos (`0 billed`). A chave continuou cifrada fora do repositório.

Opções: `market.conf`, `settlement.conf` e `mutantes/sem-perna-tarifa` passaram a usar `loop_iter` 8. Nenhuma configuração usa `optimistic_loop`, `optimistic_hashing` ou `DISPATCH(optimistic=true)`. Com `market-pendentes.conf` e `market-atomicidade.conf`, a checagem local passa em 16/16 configurações compiladas e tipadas.

## Mudanças nas especificações e nas cenas

Nenhuma asserção foi retirada ou afrouxada. As mudanças acrescentam pré-condições já provadas, fixam fatos do deploy que o Prover deixa livres e resolvem chamadas que o Prover não ligava a nenhum código.

1. **Invariantes de saldo com pré-condições provadas (`7ea60e8`).** Os passos de `transfer`, `transferFrom`, `issue` e `redeem` em `supplyEqualsTrackedSum`, `supplyEqualsAllBalances`, `individualBalanceFitsSupply` e `activeRawLockPreserved` passaram a ter `preserved` por método, com `requireInvariant balanceHookMatchesStorage` das contas tocadas e `supplyEqualsTrackedSum`. Os contraexemplos da rodada 1 partiam de saldos que somavam mais que o supply. Cada `requireInvariant` cita um invariante do mesmo spec, verificado no mesmo job. Pela documentação da Certora, a indução conjunta é sólida quando todos os invariantes citados são provados. `adminRedeem`, `transferChecks`, `delegatedChecks`, `redeemCannotWorsenDeficit`, `onlyRoleAdministrationChangesMembership` (com `onlyRootAdministersRoles`) e o `preserved redeem` de `redeemedEqualsBurned` passaram a exigir invariantes do mesmo spec. As regras paramétricas excluem funções `view`, que não escrevem estado. `onlyMovementRoutes` ganhou a instância separada `onlyMovementRoutesOnRedeem`, com as mesmas três asserções e `individualBalanceFitsSupply(from)`.
2. **Avanço monótono do tempo (`7ea60e8`).** O passo de `activeRawLockPreserved` compara a transação no instante `t` com a leitura no instante `e` e exige `t ≤ e`. Essa é a hipótese de relógio que já constava no README Certora: o timestamp de bloco não diminui entre transações.
3. **Nomes fixos nas cenas de ativos (`7ea60e8`).** `share.conf` e `currency.conf` verificam `RestrictedShareScene` ("Glina Cota", "GCOTA") e `TokenizedCurrencyScene` ("Glina Euro", "GEUR"), que herdam o contrato de produção e só fixam o nome e o símbolo do deploy. Com strings de tamanho simbólico, a cópia no construtor tem um laço sem limite e a base de todo invariante parava em "Unwinding condition". O código de execução é o de produção. Os mutantes de ativos usam as mesmas cenas (`8d2485f`).
4. **Soma inicial (`2d43cc3`).** `balanceBook` já começava em zero por `init_state axiom`. A soma `usum` desse mapa não é deduzida do `forall`, e a base de `supplyEqualsTrackedSum` falhava com soma 1 e supply 0 (job `21facc20`). Acrescentamos o `init_state axiom` de soma zero, que vale só no estado inicial.
5. **Ativo vinculado e limite de laço (`2d43cc3`).** `market.conf` e `settlement.conf` vinculam `Offer.asset` ao token da cena por `struct_link`, como `paymentToken` já era. Com isso, as provas do mercado valem para ofertas do ativo da cena. O laço de `10 ** decimals` (`decimals` é `uint8`) cabe em `loop_iter` 8. A condição de desenrolamento continua checada.
6. **Assinatura de 65 bytes (`2d43cc3`).** O summary de `ECDSA.tryRecoverCalldata` só devolve signatário para assinaturas de 65 bytes, como a função da OpenZeppelin 5.6.1. Para outros tamanhos, devolve falha. Com o tamanho fixo, o hash da assinatura deixa de ser de `bytes` de tamanho simbólico. `sequenceNeverDecreases` exclui funções `view`.
7. **Fatos de deploy do EIP-712 (`8d2485f`).** O Prover não executa o construtor para os imutáveis da OpenZeppelin, que ficavam livres: nome, versão, endereço e separador em cache. A função `deployedEip712()` exige o que o construtor `EIP712("Glina ReserveOracle", "1")` grava: os hashes do nome e da versão, o próprio endereço e o separador calculado pela referência Solidity para o `chainid` em cache. O `chainid` em cache continua livre, então a troca de cadeia segue coberta. Sem proxy, esses valores não mudam após o deploy.
8. **Leituras por endereço no oráculo (`8d2485f`, `b73ca34`).** As leituras de `totalSupply`, `totalRedeemed` e `minCoverageBps` seguem o código de cada receptor conhecido. A moeda devolve o getter real. `SupplyOnlySubject`, que só tem `totalSupply`, devolve valor livre nos outros dois. Um receptor desconhecido pode devolver qualquer valor ou reverter.
9. **Chamadas de baixo nível do `SafeERC20` (`d68633b`, `e911276`, `ecb58af`).** A OpenZeppelin 5.6.1 monta `transferFrom` em assembly, e o Prover não resolvia o seletor nem os `balanceOf` posteriores em `_move`. Ele aplicava havoc automático, que também apagava ghosts não persistentes. Uma entrada `unresolved external in SecondaryMarket._ => DISPATCH [...] default HAVOC_ECF` envia essas chamadas às implementações reais dos tokens da cena. O padrão para qualquer outro destino continua havoc, como antes. Não é o modo otimista.

### Achado sobre `revert` em summary

No commit `8d2485f`, o summary modelava a falta do getter em `SupplyOnlySubject` com `revert` dentro da função CVL. No job `33b85450`, `reachSupplyOnlyFallback` perdeu a testemunha: o `revert` do summary não é capturado pelo `try/catch` do oráculo e corta o caminho real. Descartamos esse job. Em `b73ca34`, o getter ausente passou a ser modelado como leitura livre, uma sobreaproximação que inclui o valor padrão do `catch`.

## Execuções

Todos os links abrem o relatório oficial na conta da organização (login Certora). A contagem exclui `envfreeFuncsStaticCheck`, verde em todos os jobs. O critério de prova é o da rodada 1: regra verde e sanidade sem falha.

| # | Configuração | Commit | Job e relatório | Duração | Provadas | Situação |
|---|---|---|---|---|---|---|
| 1 | `share.conf` | `7ea60e8` | [21facc20](https://app.certora.com/orgs/9hf4jivvte/jobs/21facc20-d9c2-42ac-8081-daf5dea03d28/report) | 3 min | 34 de 38 | intermediária: base de `supplyEqualsTrackedSum` sem soma inicial |
| 2 | `share.conf` | `2d43cc3` | [43bde9a8](https://app.certora.com/orgs/9hf4jivvte/jobs/43bde9a8-2ce4-4425-a6a7-5c09ae9ffd77/report) | 2 min | **35 de 38** | final |
| 3 | `currency.conf` | `2d43cc3` | [e1a8e656](https://app.certora.com/orgs/9hf4jivvte/jobs/e1a8e656-c64b-4772-aa55-660140c1fad1/report) | 63 min | **25 de 58** | final |
| 4 | `market.conf` | `2d43cc3` | [6607846f](https://app.certora.com/orgs/9hf4jivvte/jobs/6607846f-1357-4140-b258-1aa29e4647cb/report) | 118 min | 9 de 31 | intermediária: `SafeERC20` ainda em havoc |
| 5 | `market.conf` | `ecb58af` | [3d5b2458](https://app.certora.com/orgs/9hf4jivvte/jobs/3d5b2458-a838-40ae-be67-aaa180679c06/report) | 122 min | 7 de 31 | parcial: limite global do job (`HALTED`), cinco regras não terminaram |
| 6 | `settlement.conf` | `2d43cc3` | [926ddd1b](https://app.certora.com/orgs/9hf4jivvte/jobs/926ddd1b-a336-4f70-a660-c214eb415ef8/report) | 4 min | 1 de 3 | intermediária: `transferFrom` em havoc |
| 7 | `settlement.conf` | `d68633b` | [a5abea49](https://app.certora.com/orgs/9hf4jivvte/jobs/a5abea49-5735-4728-81d6-58acfe2cbf25/report) | 11 min | 1 de 3 | intermediária: `balanceOf` de `_move` em havoc |
| 8 | `settlement.conf` | `e911276` | [9f1cf362](https://app.certora.com/orgs/9hf4jivvte/jobs/9f1cf362-b360-4e42-a516-05bcf2e7ecb9/report) | 12 min | **2 de 3** | final |
| 9 | `oracle.conf` | `2d43cc3` | [ea7f24af](https://app.certora.com/orgs/9hf4jivvte/jobs/ea7f24af-048f-45ff-97a0-7cef15379e98/report) | 1 min | 13 de 20 | intermediária: imutáveis EIP-712 livres |
| 10 | `oracle.conf` | `8d2485f` | [33b85450](https://app.certora.com/orgs/9hf4jivvte/jobs/33b85450-e6a3-425b-88b9-10bdd67c12ac/report) | 16 min | descartada | `reachSupplyOnlyFallback` vácua pelo `revert` no summary |
| 11 | `oracle.conf` | `b73ca34` | [467ee5f1](https://app.certora.com/orgs/9hf4jivvte/jobs/467ee5f1-6b11-4be2-a2e4-5c981aba78c1/report) | 1 min | **16 de 20** | final |
| 12 | `mutantes/sem-carencia` | `8d2485f` | [9219d325](https://app.certora.com/orgs/9hf4jivvte/jobs/9219d325-8cf9-490b-9564-80100cf7e4c5/report) | 3 min | ver mutantes | |
| 13 | `mutantes/motivo-trocado` | `8d2485f` | [317c90f2](https://app.certora.com/orgs/9hf4jivvte/jobs/317c90f2-ea41-4cca-b3c8-ea0f6732e94f/report) | 3 min | ver mutantes | |
| 14 | `mutantes/replay-oraculo` | `b73ca34` | [1bc1ab36](https://app.certora.com/orgs/9hf4jivvte/jobs/1bc1ab36-9c3a-4518-bc90-093620e47241/report) | < 1 min | ver mutantes | |
| 15 | `market-atomicidade.conf` | `b560ab5` | [d7549214](https://app.certora.com/orgs/9hf4jivvte/jobs/d7549214-031b-4a4e-965a-bffdadfde732/report) | 14 min | 0 de 1 | `acceptIsAtomic` sozinha, sanidade `basic` (controle de `sem-perna-tarifa`) |
| 16 | `market-pendentes.conf` | `b560ab5` | [37f219b8](https://app.certora.com/orgs/9hf4jivvte/jobs/37f219b8-5c23-4467-b96f-c7c6466eddf0/report) | 120 min | 0 de 7 | as sete regras abertas no job 5; o job chegou de novo ao limite global |

`identity.conf` não mudou desde `cd7e59a` e não foi reexecutada. Vale o job `89a8baf2` da rodada 1: 9 de 11.

`b560ab5` só acrescenta `market-pendentes.conf` e `market-atomicidade.conf`. As duas usam o mesmo spec, a mesma cena e os mesmos contratos de `ecb58af` (`git diff ecb58af b560ab5` mostra só esses dois arquivos). A primeira repete `market.conf` restrita a sete regras. A segunda repete a configuração do mutante `sem-perna-tarifa` sobre o contrato original. Por isso, o resultado do mercado combina os jobs 5, 15 e 16, regra por regra.

Nas execuções finais, **94 de 161** regras estão provadas pelo critério da rodada: cota 35 de 38, moeda 25 de 58, mercado 7 de 31, liquidação 2 de 3, oráculo 16 de 20 e identidade 9 de 11. A rodada 1 tinha 70 de 159. O total subiu duas regras porque `onlyMovementRoutesOnRedeem` entrou em `CompliantToken.spec` e roda na cota e na moeda.

Entre `2d43cc3` e `8d2485f`, a cena da cota e as regras de `CompliantToken.spec` não mudaram (`git diff` vazio nesses arquivos). Por isso, os mutantes de cota em `8d2485f` comparam com o job 2.

## Resultados por cena

### Cotas (`share.conf`, job 2)

- **Provadas (35):** todos os invariantes de conservação e de trava (`supplyEqualsTrackedSum`, `supplyEqualsAllBalances`, `supplyEqualsNetIssuance`, `individualBalanceFitsSupply`, `balanceHookMatchesStorage`, `activeRawLockPreserved`, `wellFormedPolicy`, `onlyRootAdministersRoles`), as regras de movimentação `transferChecks`, `delegatedChecks`, `issueChecks`, `issuePreviewEquivalence`, `onlyMovementRoutes`, `onlyMovementRoutesOnRedeem`, `adminRedeem`, `delegatedAllowanceDebit`, `approveWritesOnlyChosenAllowance`, `revocationInvalidatesAllowance`, `policyGovernance`, `pauseGovernance`, `tokenGovernanceRoutes`, as cinco regras de `AccessControl.spec` e as testemunhas `reachTransfer`, `reachDelegatedTransfer`, `reachLockedIssue`, `reachRestrictedRedeem`, `reachReducedCap`, `reachPauseAndResume`, `reachIssuePreviewWithoutRole`, `reachIsolatedPauseRole`, `reachIsolatedPolicyRole`, `reachRoleAdministration`.
- **Só sanidade (2):** `effectiveLockFitsBalance` e `tokenRoleIdsDistinct` passam, mas acusam `invariant_not_trivial_postcondition`: são verdadeiros em qualquer estado.
- **Vácua:** `reachTruncatedIssueDeadline` (`satisfy` sem testemunha).
- A cena usa `rule_sanity: basic`, que não checa tautologias.

### Moeda tokenizada (`currency.conf`, job 3)

A cena usa `rule_sanity: advanced`. Nenhuma asserção tem contraexemplo nesta execução; os dois resultados violados são `satisfy` sem testemunha.

- **Provadas (25):** as mesmas 25 da rodada 1 (`nonpayableIssueRejectsValue`, `unconfiguredBlocksIssue`, `revertingOracleFailsClosed`, `rotationDiscardsPreviousSnapshot`, `delegatedAllowanceDebit`, `revocationInvalidatesAllowance`, `grantRequiresRoot`, `revokeRequiresRoot`, `renounceRequiresSelf` e 16 testemunhas `reach*`).
- **Asserções verdes, sanidade acusa `require` redundante (11):** `supplyEqualsTrackedSum`, `supplyEqualsAllBalances`, `supplyEqualsNetIssuance`, `individualBalanceFitsSupply`, `balanceHookMatchesStorage`, `activeRawLockPreserved`, `redeemedEqualsBurned`, `wellFormedPolicy`, `coverageParameterRange`, `onlyRootAdministersRoles` e `redeemCannotWorsenDeficit`. A checagem `require_not_redundant` diz que algum `require` ou `requireInvariant` pode ser retirado sem mudar o resultado. Pelo critério da rodada, não contamos essas regras como provadas. Na rodada 1, os passos indutivos dos invariantes de conservação e `redeemCannotWorsenDeficit` tinham contraexemplo.
- **Asserção tautológica (14):** `issueChecks`, `policyGovernance`, `pauseGovernance`, `approveWritesOnlyChosenAllowance`, `adminRedeem`, `reserveGovernance`, `transferChecks`, `delegatedChecks`, `redeemIndependentOfReserve`, `onlyMovementRoutes`, `onlyMovementRoutesOnRedeem`, `onlyRoleAdministrationChangesMembership`, `tokenGovernanceRoutes` e `reserveGovernanceRoutes`. As asserções passam, mas algumas são verdadeiras em qualquer estado da cena. Não analisamos quais. As onze regras desta lista que vêm de `CompliantToken.spec` e `AccessControl.spec` estão provadas na cota. `reserveGovernance`, `redeemIndependentOfReserve` e `reserveGovernanceRoutes` só rodam na moeda.
- **Invariantes triviais (2):** `effectiveLockFitsBalance` e `tokenRoleIdsDistinct`, como na cota.
- **Timeout (4):** em `issueUsesLiveCoverage` e `issuePreviewEquivalence`, as asserções ficaram verdes e só a subchecagem `require_not_redundant` esgotou o tempo. O relatório marca timeout. `reserveStatusMatchesSnapshot` e `rotationUsesReplacementSnapshot` esgotaram o tempo nas asserções. A propriedade central de lastro no instante da emissão continua sem prova pelo critério da rodada.
- **Sem testemunha:** `reachCoverageRoundingBoundary` (dois `satisfy`) e `reachTruncatedIssueDeadline` (vácua).

### Mercado secundário (`market.conf`, jobs 5, 15 e 16)

A cena usa `rule_sanity: advanced`, exceto o job 15 (`basic`, a mesma do mutante). O resultado abaixo vale para o spec de `ecb58af`, com as chamadas do `SafeERC20` despachadas.

- **Provadas (7):** `marketDoesNotTakeCustody`, `postingGuardsAndFreshSlot`, `quoteMatchesCeilings` e as testemunhas `reachCancellation`, `reachMarketGovernance`, `reachPublishedProposal`, `reachSettlementWithoutFee`. `marketDoesNotTakeCustody` tinha contraexemplo por havoc na rodada 1 e no job 4.
- **Asserções verdes, sanidade incompleta (3):** em `cancellationPreventsConsumption`, as asserções passam, mas o `satisfy` de controle esgotou o tempo e parte da sanidade não terminou. Em `reachRejectedCommitment`, a testemunha existe, mas a sanidade não terminou. Em `proposalGuardsAndFreshSlot`, as asserções passam e uma subchecagem `require_not_redundant` esgotou o tempo. Pelo critério da rodada, nenhuma das três conta.
- **Asserção tautológica (7):** `credentialChangesPreserveSceneBalances`, `proposalCapturesTerms`, `rawFieldsDetermineStatus`, `termsCommitmentEncoding`, `committedTermsImmutable`, `cancellationAuthority` e `marketGovernanceRoutes`. Não analisamos quais asserções são verdadeiras em qualquer estado.
- **`require` redundante (5):** `atMostOneExecutedProposalPerOffer`, `marketCallBoundary`, `nominalFeeCapped`, `treasuryNotMarket` e `wellFormedProposal`.
- **Vácua:** `onlySettlementMovesSceneTokens`. **Invariante trivial:** `marketRoleIdsDistinct`.
- **Contraexemplo (2):** `marketGovernance` e `wellFormedOffer` (passo de `postOffer`). Não analisamos os rastros.
- **Timeout (3):** `acceptIsAtomic` (job 15), `reachCompetingProposal` e `reachSettlementWithFee` (job 16).
- **Não terminaram (2):** `previewSettlementMatchesLegs` parou no limite global do job 16. `competingProposalCannotConsumeSameOffer` não rodou: a expansão passou de 1.183.032 comandos, e o limite padrão é 1.000.000.

No job 4, com o `SafeERC20` em havoc, todas as regras terminaram: 9 de 31 provadas, entre elas `cancellationPreventsConsumption`, `reachRejectedCommitment` e `reachSettlementWithFee`. Esse modelo é mais grosseiro, e as testemunhas de `satisfy` podem depender do havoc. Não contamos esse job no resultado final.

### Atomicidade e SEC-1 (`settlement.conf`, job 8)

- **Provadas (2):** `rejectsNonconformingAssetAtAdmission` e `rejectsHonestNoDelivery`. Com as chamadas do `SafeERC20` resolvidas, o modo sem entrega é rejeitado pela conferência de delta do mercado.
- **Contraexemplo:** `lateFailureRollsBack`. Os dois `satisfy` não têm testemunha, e a asserção tem contraexemplo com falha injetada na segunda perna, chamada de controle e reversão. No rastro, `FaultPayment.transferFrom` reverte antes de registrar o passo 4 do controle. Não determinamos a causa. O rollback de falhas tardias continua sem prova no Prover.

### Oráculo de reservas (`oracle.conf`, job 11)

- **Provadas (16):** `exactEip712Domain`, `domainAndTokenSeparation`, `foreignSignatureCannotAuthorize`, `rejectReplay`, `successfulSubmissionAdvancesSequence`, `sequenceNeverDecreases`, `unauthorizedAttestorCannotSubmit`, `recordedValidityBound`, `revokePreservesSequence` e as testemunhas `reachAttestorAuthorization`, `reachDeficitAttestation`, `reachDistinctDomains`, `reachExactSequenceGap`, `reachHealthyDeficitRestored`, `reachRevokedReplay`, `reachSupplyOnlyFallback`.
- **Contraexemplo por sobreaproximação:** `attestationChecks` e `coverageViewMatchesSnapshot`. Nos rastros, o destino da atestação é `SupplyOnlySubject`, e o valor de `totalRedeemed` ou `minCoverageBps` vem da leitura livre que modela o getter ausente. No contrato, essa chamada reverte e o `catch` usa o valor padrão. O contraexemplo vem do modelo, mas as duas regras continuam sem prova.
- **Sem testemunha:** `reachForeignSignature`.
- **Só sanidade:** `attestorDistinctFromRoot` (`invariant_not_trivial_postcondition`).

### Identidade (`identity.conf`)

Sem mudanças e sem nova execução. Valem as 9 de 11 do job `89a8baf2` da rodada 1.

## Mutantes

O critério é o da rodada 1: a regra-alvo é provada na cena original e violada no mutante, com a mesma cena e o mesmo spec. Comparamos o status de topo de todas as regras.

| Mutante | Original | Resultado no mutante | Situação |
|---|---|---|---|
| `sem-teto` | `issueChecks` provada na cota (rodada 1) | `issueChecks` e `issuePreviewEquivalence` violadas | **morto** (rodada 1) |
| `sem-debito-allowance` | `delegatedAllowanceDebit` provada (rodada 1) | `delegatedAllowanceDebit` violada | **morto** (rodada 1) |
| `sem-validade-maxima` | `credentialIssuance` provada (rodada 1) | `credentialIssuance` violada | **morto** (rodada 1) |
| `sem-carencia` | `transferChecks`, `delegatedChecks`, `activeRawLockPreserved` provadas (job 2) | as três violadas; nenhuma outra regra mudou | **morto** |
| `motivo-trocado` | `transferChecks`, `delegatedChecks` provadas (job 2) | as duas violadas; nenhuma outra regra mudou | **morto** |
| `replay-oraculo` | `rejectReplay`, `successfulSubmissionAdvancesSequence` provadas (job 11) | as duas violadas. `attestationChecks` também é violada, mas já era no original e não conta | **morto** |
| `sem-perna-tarifa` | `acceptIsAtomic` em timeout (job 15) | – | não executado: controle sem efeito |
| `sem-cobertura` | `issueUsesLiveCoverage` em timeout (job 3) | – | não executado: controle sem efeito |

**6 de 8 mutantes mortos.** Os dois restantes não foram submetidos porque a regra-alvo não termina no original. Um resultado no mutante não distinguiria o defeito.

## Hipóteses e limitações

- As hipóteses acrescentadas nesta rodada estão em [Mudanças](#mudanças-nas-especificações-e-nas-cenas). Cada uma descreve um fato do deploy (nomes, imutáveis EIP-712, tamanho da assinatura aceita pela OpenZeppelin), uma propriedade da cadeia (tempo monótono) ou um invariante provado no mesmo job. `struct_link` restringe as provas do mercado a ofertas do ativo da cena.
- Nenhuma configuração usa `optimistic_loop`, `optimistic_hashing` ou despacho otimista. O padrão das chamadas não resolvidas continua sendo havoc.
- O summary ECDSA continua sendo um ghost determinístico. Segurança criptográfica, malleabilidade e custódia real ficam fora do CVL.
- Na moeda, a sanidade `advanced` acusa `require` redundante nos invariantes de conservação e asserções tautológicas em regras que passam na cota. Essas regras não contam como provadas na moeda.
- `market-pendentes.conf` e `market-atomicidade.conf` repetem regras de `market.conf` sem mudar spec, cena ou opções. A atomicidade usa sanidade `basic`, como o mutante que ela controla.
- Sem prova no Prover: lastro no instante da emissão (`issueUsesLiveCoverage`, `reserveStatusMatchesSnapshot` em timeout), atomicidade da liquidação no mercado (`acceptIsAtomic` em timeout), rollback de falha tardia (`lateFailureRollsBack` com contraexemplo), checagens da atestação (`attestationChecks`, contraexemplo por sobreaproximação), governança do mercado e boa formação da oferta (`marketGovernance`, `wellFormedOffer`, contraexemplos não analisados) e os invariantes de conservação na moeda (sanidade acusa `require` redundante).
- Para essas propriedades, continuam valendo o modelo Z3 e os testes Hardhat da [matriz](../../verification/matriz-evidencias.md).
