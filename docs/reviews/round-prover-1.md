# Rodada Prover-1: Certora Prover clássico (2026-11-29)

Primeira execução das especificações CVL no Certora Prover. Usamos só o Prover clássico (`product: PROVER`), na franquia gratuita, com saldo pré-pago zero, e todos os jobs registraram `0 billed`. Não usamos AutoProver, AutoFuzzer nem AI Auditor. Este documento traz só o que os relatórios oficiais mostram. Onde não analisamos a causa de um contraexemplo, dizemos isso. [Cenas e hipóteses](../../verification/certora/README.md) · [Matriz de evidências](../../verification/matriz-evidencias.md) · [Ordem de submissão](../../verification/certora/ordem-prover.md)

## Ambiente

| Item | Valor |
|---|---|
| CLI | certora-cli 8.20.3, a versão mais recente no PyPI em 2026-11-29. Aceita a chave de API nova (69 caracteres) e a legada. |
| Prover no servidor | 8.20.3 (`cvt_version.json` do relatório) |
| Compilador e dependências | solc 0.8.28 nativo, otimizador 200, OpenZeppelin Contracts 5.6.1, JDK 21 local para o typechecker |
| Opções | as dos `.conf`: `rule_sanity` `advanced` (moeda, mercado, liquidação) ou `basic` (demais); sem `optimistic_loop`, sem `loop_iter` (padrão 1), sem `optimistic_hashing` |
| Franquia | Cada job reservou 120 minutos (`Reserved 120 minutes: 120 free, 0 billed`). A franquia mensal é de 2.000 minutos gratuitos. |

A chave ficou cifrada com DPAPI fora do repositório e foi carregada em `CERTORAKEY` só no processo de envio. Ela não aparece em arquivos, logs ou commits.

## Correções antes das execuções válidas

1. **Caminhos do Windows (`51b1906`).** O primeiro envio de `currency.conf` (job `c3595372`, commit `39ad99e`) falhou no servidor em 4 s, antes de qualquer regra. O motivo foi `NoSuchFileException` em `verification\certora\AccessControl.spec`: o Prover roda em Linux e recebeu caminhos com barra invertida. O adaptador `support/windows/sitecustomize.py` passou a gravar em POSIX o spec principal, os imports, o `srclist` e os arquivos de origem. Specs, configurações e contratos não mudaram.
2. **Regras importadas (`cd7e59a`).** A documentação de imports da Certora diz que regras e invariantes importados "must be explicitly `use`d". Nenhum spec tinha `use`. Na execução válida de `currency.conf` em `51b1906` (job `5627f7bc`), só rodaram as 18 regras e 2 invariantes do próprio `TokenizedCurrency.spec`. Nessa configuração, `share.conf` não verificaria nenhuma propriedade. Acrescentamos `use rule` e `use invariant` para as 22 regras e 9 invariantes de `CompliantToken.spec` e para as 5 regras e 1 invariante de `AccessControl.spec`, em `RestrictedShare.spec` e `TokenizedCurrency.spec`. O texto das propriedades não mudou.
3. **Tipagem revelada pelo `use` (`cd7e59a`).** Ao serem usadas, `delegatedChecks` e `issuePreviewEquivalence` falharam no typechecker: "Assigning to a CVL variable after it is accessed is disallowed". As duas passaram a declarar a variável e atribuir em `if/else`, com o mesmo valor. A checagem local voltou a 14/14. O rótulo anterior `compila-local` não tipava regras importadas sem `use`.

`AccessControl.spec` também é importado por `SecondaryMarket.spec`, `SettlementScene.spec`, `ReserveOracle.spec` e `IdentityRegistry.spec` sem `use`. Nessas cenas, suas regras não rodaram.

## Como ler os resultados

- **Provada.** Regra verde com a sanidade da configuração sem falha. Só neste caso usamos `verificada-prover`.
- **Desenrolamento de laço.** Com `loop_iter` = 1 e sem `optimistic_loop`, o Prover roda em modo pessimista e acusa "Unwinding condition in a loop" quando um laço pode passar do limite. Pela documentação, isso indica que o limite não bastou, não uma violação da propriedade. Os laços vêm de `string` e `bytes` de tamanho simbólico: `name`/`symbol` no construtor e em `symbol()`, `eip712Domain()` e as estruturas com `bytes` em `submitProposal`. Registramos como `inconclusiva` e não ativamos `optimistic_loop`, que acrescentaria uma hipótese não sólida.
- **Limite de hash.** "Trying to hash a non-constant length array whose length may exceed the bound" aparece quando o Prover precisa do hash de `bytes` de tamanho simbólico, como a assinatura do oráculo. Também registramos como `inconclusiva`, sem `optimistic_hashing`.
- **Havoc automático.** Quando o Prover não resolve o destino de uma chamada, ele aplica "AUTO havoc" ao retorno. Os contraexemplos marcados assim dependem de valores arbitrários devolvidos por chamadas não resolvidas. Isso é artefato de modelagem, não defeito do contrato.
- **Sanidade.** `rule_not_vacuous` indica que os `require` se contradizem, ou seja, prova vácua. `assertion_not_tautological`, `require_not_redundant` e `invariant_not_trivial_postcondition` indicam asserção tautológica, `require` redundante ou invariante verdadeiro em qualquer estado. Nenhum desses casos conta como `verificada-prover`.
- **Contraexemplo de pré-estado inalcançável.** Uma regra ou passo indutivo que assume um invariante insuficiente pode partir de um estado que o contrato nunca atinge. Indicamos o invariante que faltou só onde lemos o rastro.

## Execuções

Todos os links abrem o relatório oficial na conta da organização (login Certora). A contagem exclui a checagem `envfreeFuncsStaticCheck`, verde em todos os jobs.

| # | Configuração | Commit | Job e relatório | Duração | Provadas | Violadas ou inconclusivas | Timeout | Só sanidade |
|---|---|---|---|---|---|---|---|---|
| 1 | `currency.conf` | `39ad99e` | [c3595372](https://app.certora.com/orgs/9hf4jivvte/jobs/c3595372-7106-4958-8589-3b3d46c8f4de/report) | 4 s | falha de ambiente, nenhuma regra | – | – | – |
| 2 | `currency.conf` (sem `use`) | `51b1906` | [5627f7bc](https://app.certora.com/orgs/9hf4jivvte/jobs/5627f7bc-5eb3-41d4-b2d9-678f3e16b9b9/report) | 40 min | 10 | 5 | 3 | 2 |
| 3 | `market.conf` | `51b1906` | [5e97d5dc](https://app.certora.com/orgs/9hf4jivvte/jobs/5e97d5dc-4f19-4e6b-a626-22561c87f02b/report) | 73 min | 8 | 18 | 1 | 4 |
| 4 | `share.conf` | `cd7e59a` | [653eee99](https://app.certora.com/orgs/9hf4jivvte/jobs/653eee99-2b99-40bf-a04b-bad542193277/report) | 3 min | 20 | 17 | 0 | 0 |
| 5 | `currency.conf` (com `use`) | `cd7e59a` | [e21f86eb](https://app.certora.com/orgs/9hf4jivvte/jobs/e21f86eb-1bce-4aca-bc0d-eedca28bfd15/report) | 60 min | 25 | 22 | 4 | 6 |
| 6 | `settlement.conf` | `cd7e59a` | [7ceed6a3](https://app.certora.com/orgs/9hf4jivvte/jobs/7ceed6a3-0b00-4ab4-afcc-3f78dafc0064/report) | 8 min | 1 | 2 | 0 | 0 |
| 7 | `oracle.conf` | `cd7e59a` | [9a660df8](https://app.certora.com/orgs/9hf4jivvte/jobs/9a660df8-0223-4894-bc2d-0e97a7198458/report) | 1 min | 7 | 13 | 0 | 0 |
| 8 | `identity.conf` | `cd7e59a` | [89a8baf2](https://app.certora.com/orgs/9hf4jivvte/jobs/89a8baf2-9177-4d24-a3ef-e364859b31c4/report) | 1 min | 9 | 0 | 0 | 2 |
| 9 | `mutantes/sem-teto` | `cd7e59a` | [16f2c9af](https://app.certora.com/orgs/9hf4jivvte/jobs/16f2c9af-8eea-43ff-a332-24f1909bcc61/report) | 3 min | ver mutantes | | | |
| 10 | `mutantes/sem-debito-allowance` | `cd7e59a` | [7644b3b0](https://app.certora.com/orgs/9hf4jivvte/jobs/7644b3b0-5138-4151-884e-c0b648e06cdb/report) | 3 min | ver mutantes | | | |
| 11 | `mutantes/sem-validade-maxima` | `cd7e59a` | [9f06108b](https://app.certora.com/orgs/9hf4jivvte/jobs/9f06108b-a296-496c-be3f-15923def2699/report) | < 1 min | ver mutantes | | | |

Nas execuções finais de cada cena (linhas 3 a 8), 70 de 159 regras e invariantes foram provados: 25 de 57 na moeda, 20 de 37 nas cotas, 8 de 31 no mercado, 1 de 3 na liquidação, 7 de 20 no oráculo e 9 de 11 na identidade.

`market.conf` rodou em `51b1906`, antes das linhas `use`. `SecondaryMarket.spec`, a cena e os contratos são idênticos em `cd7e59a`, mas as regras de `AccessControl.spec` não rodaram nessa cena.

## Resultados por cena

### Moeda tokenizada: lastro e compliance (`currency.conf`)

Execução com `use` (job 5): 57 regras e invariantes, sendo 20 de `TokenizedCurrency.spec`, 31 de `CompliantToken.spec` e 6 de `AccessControl.spec`.

- **Provadas (25):** `nonpayableIssueRejectsValue`, `unconfiguredBlocksIssue`, `revertingOracleFailsClosed`, `rotationDiscardsPreviousSnapshot`, `delegatedAllowanceDebit`, `revocationInvalidatesAllowance`, `grantRequiresRoot`, `revokeRequiresRoot`, `renounceRequiresSelf` e as testemunhas `reachCoveredIssue`, `reachDeficitBlocksIssue`, `reachExpiryBoundary`, `reachRedeemDuringDeficit`, `reachReserveGovernance`, `reachUnconfiguredIssue`, `reachTransfer`, `reachDelegatedTransfer`, `reachLockedIssue`, `reachRestrictedRedeem`, `reachReducedCap`, `reachPauseAndResume`, `reachIssuePreviewWithoutRole`, `reachIsolatedPauseRole`, `reachIsolatedPolicyRole`, `reachRoleAdministration`.
- **Timeout (4):** `issueUsesLiveCoverage`, `issuePreviewEquivalence`, `reserveStatusMatchesSnapshot`, `rotationUsesReplacementSnapshot`. Nas duas primeiras, as subchecagens que esgotaram o tempo são de `require_not_redundant`; o status da regra no relatório é timeout, e a registramos assim. A propriedade central de lastro no instante da emissão continua sem prova no Prover.
- **Só sanidade (6):** `issueChecks`, `policyGovernance`, `pauseGovernance`, `approveWritesOnlyChosenAllowance`, `redeemIndependentOfReserve` e `reserveGovernance` passam, mas têm asserções tautológicas (`assertion_not_tautological`). Em `issueChecks`, 7 das 8 asserções são tautológicas nesta cena. As quatro primeiras foram provadas em `share.conf`, que usa `rule_sanity: basic`, sem a checagem de tautologia. Por isso, a prova delas na cota tem essa ressalva.
- **Invariantes:** nenhum foi provado. As bases do construtor são inconclusivas por laço. Os passos indutivos de `supplyEqualsTrackedSum`, `supplyEqualsAllBalances`, `individualBalanceFitsSupply`, `activeRawLockPreserved` e `redeemedEqualsBurned` (passo `redeem`) têm contraexemplos, como na cota e no job 2.
- **Contraexemplos:** `redeemCannotWorsenDeficit`, `transferChecks`, `delegatedChecks`, `adminRedeem`, `onlyMovementRoutes` e `onlyRoleAdministrationChangesMembership`. Os rastros deste job não foram analisados. A análise de `redeemCannotWorsenDeficit` no job 2 está abaixo.
- **Inconclusivas por laço:** `tokenGovernanceRoutes` e `reserveGovernanceRoutes` (`symbol()`), que também acusam checagens de sanidade.
- **Sem testemunha:** `reachCoverageRoundingBoundary` (dois `satisfy`) e `reachTruncatedIssueDeadline` (vácua).

Execução anterior, só com as regras de `TokenizedCurrency.spec` (job 2):

- **Provadas (10):** `nonpayableIssueRejectsValue`, `unconfiguredBlocksIssue`, `revertingOracleFailsClosed`, `rotationDiscardsPreviousSnapshot` e as testemunhas `reachCoveredIssue`, `reachDeficitBlocksIssue`, `reachExpiryBoundary`, `reachRedeemDuringDeficit`, `reachReserveGovernance`, `reachUnconfiguredIssue`.
- **Timeout (3):** `issueUsesLiveCoverage`, `reserveStatusMatchesSnapshot`, `rotationUsesReplacementSnapshot`. A propriedade central de lastro no instante da emissão continua sem prova no Prover.
- **Contraexemplos de pré-estado inalcançável:** `redeemCannotWorsenDeficit` (saldo `MAX_UINT256` com `totalSupply` = 1) e o passo `redeem` de `redeemedEqualsBurned` (`totalSupply` = 381, saldo maior e contadores-fantasma inconsistentes). Nos dois, o estado viola `individualBalanceFitsSupply`, que a regra não exige. O `preserved` de `redeemedEqualsBurned` só exige `supplyEqualsTrackedSum`.
- **Inconclusivas por laço:** bases de `coverageParameterRange` e `redeemedEqualsBurned`; `symbol()` em `reserveGovernanceRoutes`.
- **Sem testemunha:** dois dos três `satisfy` de `reachCoverageRoundingBoundary`.
- **Sanidade:** `redeemIndependentOfReserve` e `reserveGovernance` têm asserções tautológicas ou `require` redundante. `reserveGovernanceRoutes` acusa as mesmas checagens para os métodos que não mudam oráculo nem `k`.

### Cotas (`share.conf`)

- **Provadas (20):** `issueChecks`, `issuePreviewEquivalence`, `delegatedAllowanceDebit`, `approveWritesOnlyChosenAllowance`, `revocationInvalidatesAllowance`, `policyGovernance`, `pauseGovernance`, `grantRequiresRoot`, `revokeRequiresRoot`, `renounceRequiresSelf` e as testemunhas `reachTransfer`, `reachDelegatedTransfer`, `reachLockedIssue`, `reachRestrictedRedeem`, `reachReducedCap`, `reachPauseAndResume`, `reachIssuePreviewWithoutRole`, `reachIsolatedPauseRole`, `reachIsolatedPolicyRole`, `reachRoleAdministration`.
- **Invariantes (9 + 1 de AccessControl):** nenhum foi provado. Todas as bases do construtor são inconclusivas por laço (`name`, `symbol`). Os passos indutivos de `supplyEqualsTrackedSum`, `supplyEqualsAllBalances`, `individualBalanceFitsSupply` e `activeRawLockPreserved` têm contraexemplos. No passo `transfer` de `supplyEqualsTrackedSum`, o pré-estado tem `balanceBook` diferente de `_balances`, o que `balanceHookMatchesStorage` excluiria. O invariante não o exige, e o contraexemplo parte de um estado inalcançável. Os demais passos não foram analisados.
- **Contraexemplos não analisados:** `transferChecks`, `delegatedChecks` (delta de saldo do titular), `adminRedeem`, `onlyMovementRoutes` (`redeem` com `minted` alterado) e `onlyRoleAdministrationChangesMembership` (`grantRole`, `revokeRole`). Essas regras assumem os invariantes acima, que não foram provados.
- **Inconclusiva por laço:** `tokenGovernanceRoutes` (`symbol()`).
- **Vácua:** `reachTruncatedIssueDeadline` (`rule_not_vacuous` e `satisfy` sem testemunha).
- **Sanidade:** a cena usa `rule_sanity: basic`, que não checa asserções tautológicas. Na moeda, com `advanced`, `issueChecks`, `policyGovernance`, `pauseGovernance` e `approveWritesOnlyChosenAllowance` acusaram asserções tautológicas.

### Mercado secundário (`market.conf`)

- **Provadas (8):** `postingGuardsAndFreshSlot`, `quoteMatchesCeilings` e as testemunhas `reachPublishedProposal`, `reachCompetingProposal`, `reachCancellation`, `reachMarketGovernance`, `reachSettlementWithFee`, `reachSettlementWithoutFee`.
- **Havoc automático:** `acceptIsAtomic` e `marketDoesNotTakeCustody`. Os contraexemplos usam o retorno arbitrário da chamada de baixo nível de `SafeERC20` e dos `balanceOf` posteriores em `_move`, que o Prover não resolveu (`_offers[_].asset`). O relatório sugere uma entrada `links` para essas chamadas.
- **Contraexemplos não analisados:** `marketGovernance` (listagem) e `previewSettlementMatchesLegs`, sem chamadas havocadas.
- **Inconclusivas por laço (14):** os invariantes de ofertas e propostas, `nominalFeeCapped`, `treasuryNotMarket`, `marketCallBoundary`, `committedTermsImmutable`, `proposalCapturesTerms`, `cancellationPreventsConsumption`, `competingProposalCannotConsumeSameOffer`, `onlySettlementMovesSceneTokens`, `marketGovernanceRoutes`, `marketRoleIdsDistinct` e `reachRejectedCommitment`. Os laços estão em `submitProposal` e `postOffer`.
- **Timeout:** `proposalGuardsAndFreshSlot`.
- **Sanidade:** `cancellationAuthority`, `credentialChangesPreserveSceneBalances`, `rawFieldsDetermineStatus` e `termsCommitmentEncoding` (asserção tautológica ou `require` redundante).

### Atomicidade e SEC-1 (`settlement.conf`)

- **Provada:** `rejectsNonconformingAssetAtAdmission`. A API de produção recusa na listagem o ativo cujo código não é o canônico (SEC-1).
- **Havoc automático:** `rejectsHonestNoDelivery`. O mesmo havoc de `_move` faz a conferência de delta passar no modo sem entrega.
- **Vácua:** `lateFailureRollsBack` (`rule_not_vacuous`, dois `satisfy` sem testemunha). O rollback de falhas tardias continua sem prova no Prover.

### Oráculo de reservas (`oracle.conf`)

- **Provadas (7):** `revokePreservesSequence` e as testemunhas `reachAttestorAuthorization`, `reachDeficitAttestation`, `reachDistinctDomains`, `reachHealthyDeficitRestored`, `reachRevokedReplay`, `reachSupplyOnlyFallback`.
- **Inconclusivas por limite de hash (9):** `attestationChecks`, `rejectReplay`, `successfulSubmissionAdvancesSequence`, `sequenceNeverDecreases` (também laço em `eip712Domain()`), `unauthorizedAttestorCannotSubmit`, `foreignSignatureCannotAuthorize`, `recordedValidityBound`, `attestorDistinctFromRoot` e `reachExactSequenceGap`.
- **Contraexemplos não analisados:** `exactEip712Domain`, `domainAndTokenSeparation` e `coverageViewMatchesSnapshot`, sem chamadas havocadas.
- **Sem testemunha:** `reachForeignSignature`.

### Identidade (`identity.conf`)

- **Provadas (9):** `credentialIssuance`, `credentialRevocation`, `exclusionCannotBeReversed`, `issuedCredentialExpires`, `issuedCredentialRemainsValid`, `zeroWalletHasNoCredential` e as testemunhas `reachCredentialAtMaximumValidity`, `reachCredentialExpiry`, `reachRevocation`.
- **Sanidade:** `excludedWalletNeverVerified` e `registrarDistinctFromRoot` passam, mas acusam `invariant_not_trivial_postcondition`: são verdadeiros em qualquer estado, não só nos alcançáveis. Não contamos como `verificada-prover`.

## Mutantes

Um mutante só conta como controle negativo efetivo quando a regra-alvo é provada na cena original e violada no mutante. Comparamos o status de topo de todas as regras entre o original e o mutante.

| Mutante | Regra-alvo no original | Resultado no mutante | Situação |
|---|---|---|---|
| `sem-teto` | `issueChecks` provada em `share.conf` (sanidade `basic`) | `issueChecks` e `issuePreviewEquivalence` violadas; nenhuma outra regra mudou | **morto** |
| `sem-debito-allowance` | `delegatedAllowanceDebit` provada | `delegatedAllowanceDebit` violada; nenhuma outra regra mudou | **morto** |
| `sem-validade-maxima` | `credentialIssuance` provada | `credentialIssuance` violada | **morto** |
| `sem-carencia` | `transferChecks`, `delegatedChecks`, `activeRawLockPreserved` violadas no original | – | não executado: controle sem efeito |
| `motivo-trocado` | `transferChecks`, `delegatedChecks` violadas no original | – | não executado: controle sem efeito |
| `sem-cobertura` | `issueUsesLiveCoverage` em timeout nos jobs 2 e 5 | – | não executado: controle sem efeito |
| `sem-perna-tarifa` | `acceptIsAtomic` violada por havoc no original | – | não executado: controle sem efeito |
| `replay-oraculo` | alvos inconclusivos por limite de hash | – | não executado: controle sem efeito |

## Hipóteses e limitações

- As hipóteses das cenas continuam as do [README Certora](../../verification/certora/README.md#cenas-e-hipóteses): summary ECDSA determinístico no oráculo, hash imutável simbólico no mercado nominal, relógio comum entre chamada e prévia, avanço monótono do tempo e `init_state axiom` dos fantasmas.
- Nenhuma hipótese foi acrescentada para obter aprovação: sem `optimistic_loop`, sem `optimistic_hashing`, sem `loop_iter` maior, sem novos `require` nem `requireInvariant`. As mudanças de spec desta rodada estão descritas em [Correções](#correções-antes-das-execuções-válidas).
- Uma regra provada vale para o bytecode compilado nas condições da cena. As regras com `requireInvariant` de invariantes não provados nesta rodada (por exemplo, `issueChecks` e `delegatedAllowanceDebit` assumem `individualBalanceFitsSupply`) são provas condicionais a esses invariantes.
- O que fica sem prova no Prover: invariantes de conservação, lastro no instante da emissão, atomicidade com rollback, ausência de custódia e verificações de assinatura e replay do oráculo. Para essas propriedades, continuam valendo o modelo Z3 e os testes Hardhat da [matriz](../../verification/matriz-evidencias.md).

## Próximos passos (não executados)

- Incluir nos `preserved` e nas regras os `requireInvariant` que os contraexemplos indicam (`balanceHookMatchesStorage`, `individualBalanceFitsSupply`), com os invariantes provados na mesma execução.
- Resolver as chamadas de `_move` com `links` para os tokens da cena, em vez de havoc automático.
- Fixar `name`, `symbol` e o tamanho da assinatura nas cenas, ou provar as bases em harness próprio, para tirar o desenrolamento de laço e o limite de hash sem hipóteses otimistas.
- Usar as regras de `AccessControl.spec` também nas cenas de mercado, oráculo e identidade.
