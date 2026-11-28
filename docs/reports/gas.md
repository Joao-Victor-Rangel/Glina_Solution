# R08 — Eficiência de gas

- Commit base do checkout, obtido por `git rev-parse HEAD` em tempo de execução: `290ddae0037c64dd7263bd64f93c06889adc5ac8`. Os benchmarks são executados sobre os arquivos presentes no checkout.
- Hardhat 3.23.0, OpenZeppelin Contracts 5.6.1, Node v24.18.0.
- Solc 0.8.28+commit.7893614a, otimizador ativo, `runs = 200`, alvo EVM `cancun`. Configuração lida dos artefatos do benchmark.
- Reprodução em `contracts/` com `npx hardhat test solidity` e `npm run gas`. O script roda a suíte inteira pelo CLI local do Hardhat e requer o compilador no cache. A saída integral dessa execução está abaixo.

## Metodologia

Cada linha usa o delta entre duas leituras de `gasleft()` em torno de um `CALL` ou `STATICCALL`, incluindo o pequeno custo da chamada e da cópia do retorno no teste. Os argumentos, papéis, credenciais, saldos, allowances, assinaturas e hashes das ordens são preparados fora do intervalo. As leituras para verificar os efeitos vêm depois. Cada teste parte do estado preparado em `setUp`. Nos pares executados no mesmo teste, os contratos da amostra e do baseline são distintos.

As linhas comparam **gas bruto de execução interna**. Uma transação tem gas intrínseco de 21.000, custo de calldata e regras de reembolso e de piso de calldata do fork ativo. O recibo também usa a entrada de nível superior da EVM, enquanto o teste usa uma chamada interna. Por exemplo, zerar um saldo ou revogar uma credencial pode gerar reembolso no fim da transação, fora de `gasleft()`. Assim, os valores abaixo também servem para views chamadas por outro contrato. Uma consulta `eth_call` roda sem cobrança on-chain ao usuário.

Saldo zerado ou existente descreve a transição de storage, chamada de “fria” ou “quente” no escopo do R08. A temperatura de acesso da EVM é independente e reinicia por transação. A execução começa sem pré-leituras dos alvos medidos no teste. A segunda perna em BRL reutiliza acessos da primeira durante a mesma chamada de liquidação.

Os dois tokens usam a mesma política nas comparações diretas, com teto 1.000, grupo A e carência de 30 dias. O remetente da transferência tem carência vencida. O destino com saldo da emissão tem trava vigente; o destino zerado começa sem trava. As emissões começam com supply positivo. O resgate usa uma carteira travada e, na moeda, parte de contador de resgates zero. O `transferFrom` direto consome allowance finita e deixa saldo de allowance. As views medem o caminho `Reason.OK`.

O mercado reutiliza a configuração do cenário R03, com EUR/BRL sem teto e sem carência nova, quantidade 10.000, pagamento 58.500 e tarifa 585, nas unidades mínimas. Cada grupo de três pernas usa dois tokens, os mesmos saldos e allowances exatas. O contrato auxiliar repete o caminho de três `transferFrom` com as moedas do projeto e com ERC20 puro, incluindo o aquecimento compartilhado das duas pernas em BRL. O percentual é `(medido − baseline) / baseline`. Onde o ERC20 puro carece de operação equivalente, a tabela usa “—”.

## Tokens e views

| Operação | Estado inicial | Gas | Baseline OZ | Diferença (gas) | Diferença (%) |
| --- | --- | ---: | ---: | ---: | ---: |
| RestrictedShare.transfer | Destino zerado | 62.875 | transfer (32.942) | +29.933 | +90,87% |
| RestrictedShare.transfer | Destino com saldo | 45.775 | transfer (15.842) | +29.933 | +188,95% |
| RestrictedShare.transferFrom | Destino zerado | 77.421 | transferFrom (38.602) | +38.819 | +100,56% |
| RestrictedShare.transferFrom | Destino com saldo | 60.321 | transferFrom (21.502) | +38.819 | +180,54% |
| RestrictedShare.issue | Destino zerado | 102.451 | mint (32.553) | +69.898 | +214,72% |
| RestrictedShare.issue | Destino com saldo | 48.191 | mint (15.453) | +32.738 | +211,86% |
| RestrictedShare.redeem | Parcial | 25.246 | burn (15.556) | +9.690 | +62,29% |
| RestrictedShare.redeem | Integral | 25.246 | burn (15.556) | +9.690 | +62,29% |
| RestrictedShare.setPolicy | Atualização | 28.113 | — | — | — |
| RestrictedShare.canTransfer | Destino zerado | 37.506 | — | — | — |
| RestrictedShare.canTransfer | Destino com saldo | 37.506 | — | — | — |
| RestrictedShare.canTransferFrom | Destino zerado | 48.735 | — | — | — |
| RestrictedShare.canTransferFrom | Destino com saldo | 48.735 | — | — | — |
| RestrictedShare.canIssue | Destino zerado | 26.055 | — | — | — |
| RestrictedShare.canIssue | Destino com saldo | 26.055 | — | — | — |
| TokenizedCurrency.transfer | Destino zerado | 62.874 | transfer (32.942) | +29.932 | +90,86% |
| TokenizedCurrency.transfer | Destino com saldo | 45.774 | transfer (15.842) | +29.932 | +188,94% |
| TokenizedCurrency.transferFrom | Destino zerado | 77.458 | transferFrom (38.603) | +38.855 | +100,65% |
| TokenizedCurrency.transferFrom | Destino com saldo | 60.358 | transferFrom (21.503) | +38.855 | +180,70% |
| TokenizedCurrency.issue | Destino zerado | 121.147 | mint (32.553) | +88.594 | +272,15% |
| TokenizedCurrency.issue | Destino com saldo | 66.887 | mint (15.453) | +51.434 | +332,84% |
| TokenizedCurrency.redeem | Parcial | 47.451 | burn (15.556) | +31.895 | +205,03% |
| TokenizedCurrency.redeem | Integral | 47.451 | burn (15.556) | +31.895 | +205,03% |
| TokenizedCurrency.setPolicy | Atualização | 28.142 | — | — | — |
| TokenizedCurrency.canTransfer | Destino zerado | 37.546 | — | — | — |
| TokenizedCurrency.canTransfer | Destino com saldo | 37.546 | — | — | — |
| TokenizedCurrency.canTransferFrom | Destino zerado | 48.828 | — | — | — |
| TokenizedCurrency.canTransferFrom | Destino com saldo | 48.828 | — | — | — |
| TokenizedCurrency.canIssue | Destino zerado | 44.471 | — | — | — |
| TokenizedCurrency.canIssue | Destino com saldo | 44.471 | — | — | — |

## Registro, oráculo e mercado

| Operação | Estado inicial | Gas | Baseline OZ | Diferença (gas) | Diferença (%) |
| --- | --- | ---: | ---: | ---: | ---: |
| IdentityRegistry.issue | Nova credencial | 34.717 | — | — | — |
| IdentityRegistry.issue | Renovação | 15.402 | — | — | — |
| IdentityRegistry.revoke | Credencial presente | 36.629 | — | — | — |
| IdentityRegistry.revoke | Credencial ausente | 33.829 | — | — | — |
| ReserveOracle.submit | Primeira atestação | 78.281 | — | — | — |
| ReserveOracle.submit | Renovação | 44.081 | — | — | — |
| SecondaryMarket.postOffer | Primeira oferta | 113.118 | — | — | — |
| SecondaryMarket.postOffer | Contador existente | 96.018 | — | — | — |
| SecondaryMarket.submitProposal | Primeira proposta | 212.502 | — | — | — |
| SecondaryMarket.submitProposal | Contador existente | 195.402 | — | — | — |
| Três transferFrom de moedas com guardas | Três destinos zerados | 185.740 | 3× transferFrom OZ (107.379) | +78.361 | +72,98% |
| SecondaryMarket.acceptProposal | Três destinos zerados | 295.358 | 3× transferFrom OZ (107.379) | +187.979 | +175,06% |
| Três transferFrom de moedas com guardas | Três destinos com saldo | 134.440 | 3× transferFrom OZ (56.079) | +78.361 | +139,73% |
| SecondaryMarket.acceptProposal | Três destinos com saldo | 244.058 | 3× transferFrom OZ (56.079) | +187.979 | +335,20% |

## De onde vem o custo

- **Transferências e views.** Pausa, até duas consultas ao registro por carteira (verificação/validade e grupo), máscara de grupos, saldo do remetente, leitura da trava e teto do destinatário. A delegação também lê allowance na view e a atualiza na execução.
- **Emissão.** O delta sobre `mint` reúne o papel de emissor, elegibilidade do destinatário, folga do supply, teto, gravação da trava e evento `Issued`. No cenário com saldo, a moeda consome 18.696 gas a mais que a cota na emissão e 18.416 na view `canIssue`. O caminho adicional lê o oráculo e seus slots de reserva, confere validade e calcula cobertura usando o supply e o contador de resgates. A diferença entre os contratos também inclui despacho e código gerado.
- **Resgate.** Papel de resgatador, ajuste da trava e evento `Redeemed`. O contador de resgates da moeda passa de zero a positivo. No resgate parcial, a moeda consome 22.205 gas a mais que a cota, incluindo diferenças de código gerado.
- **Política e registro.** `setPolicy` checa o papel e os parâmetros, grava a política, incrementa a versão e emite evento. No registro, o papel de registrador, a validação de validade, o slot empacotado e os eventos determinam o custo. Revogar um slot preenchido e um slot já zerado são escritas diferentes.
- **Oráculo.** A submissão inclui hash EIP-712, recuperação da assinatura, papel do atestador, validade e sequência, consultas ao token, cálculo de cobertura e gravações do registro. O cenário mede atestação válida e coberta. A renovação muda o valor da reserva e os metadados, com marca de resgates zero em ambos os casos.
- **Mercado.** Oferta e proposta pagam pelos registros, contadores, hashes e eventos. A proposta lê versões de política. O delta de `acceptProposal` sobre OZ agrega guardas dos tokens, pré-validação, proteção de reentrância, conferência dos deltas de saldo, consumo das ordens e evento. No cenário com saldos existentes, o aceite custa 109.618 gas a mais que as três transferências isoladas das moedas com guardas. Esse é um delta líquido entre caminhos, pois a pré-validação do mercado aquece acessos usados na transferência.

## Otimização proposta

Esta rodada mede o código de produção em sua forma atual. Um próximo experimento pode combinar a leitura da validade e do grupo no `IdentityRegistry` em uma chamada por carteira. A variante precisa preservar a prioridade dos motivos na função `_check` e medir o efeito usando os mesmos cenários. As diferenças observadas acima comparam operações e contratos. A proposta ainda carece de medição.

## Saída real de `npm run gas`

```text
$ node node_modules/hardhat/dist/src/cli.js test solidity

Compiled 6 Solidity files with solc 0.8.28 (evm target: cancun)

Running Solidity tests

  test/Gas.t.sol:GasRegistryOracleTest
R08 identity.revoke.present 36629
    ✔ test_Gas_RevokeCredential()
R08 identity.revoke.absent 33829
    ✔ test_Gas_RevokeAbsentCredential()
R08 identity.issue.renew 15402
    ✔ test_Gas_RenewCredential()
R08 oracle.submit.renew 44081
    ✔ test_Gas_RenewAttestation()
R08 identity.issue.new 34717
    ✔ test_Gas_IssueNewCredential()
R08 oracle.submit.first 78281
    ✔ test_Gas_FirstAttestation()

  test/Gas.t.sol:GasSettlementEmptyTest
R08 market.threeTransferFrom.empty 185740
R08 market.threeTransferFrom.empty.oz 107379
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.empty 295358
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasOrdersTest
R08 market.submitProposal.next 195402
    ✔ test_Gas_SubmitNextProposal()
R08 market.submitProposal.first 212502
    ✔ test_Gas_SubmitFirstProposal()
R08 market.postOffer.next 96018
    ✔ test_Gas_PostNextOffer()
R08 market.postOffer.first 113118
    ✔ test_Gas_PostFirstOffer()

  test/Gas.t.sol:GasSettlementFundedTest
R08 market.threeTransferFrom.funded 134440
R08 market.threeTransferFrom.funded.oz 56079
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.funded 244058
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasCurrencyTest
R08 currency.transfer.funded 45774
R08 currency.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 currency.transferFrom.funded 60358
R08 currency.transferFrom.funded.oz 21503
    ✔ test_Gas_TransferFromFunded()
R08 currency.transferFrom.empty 77458
R08 currency.transferFrom.empty.oz 38603
    ✔ test_Gas_TransferFromEmpty()
R08 currency.transfer.empty 62874
R08 currency.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 currency.setPolicy.update 28142
    ✔ test_Gas_SetPolicy()
R08 currency.redeem.partial 47451
R08 currency.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 currency.redeem.full 47451
R08 currency.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 currency.issue.funded 66887
R08 currency.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 currency.issue.empty 121147
R08 currency.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 currency.canTransfer.funded 37546
    ✔ test_Gas_CanTransferFunded()
R08 currency.canTransferFrom.funded 48828
    ✔ test_Gas_CanTransferFromFunded()
R08 currency.canTransferFrom.empty 48828
    ✔ test_Gas_CanTransferFromEmpty()
R08 currency.canTransfer.empty 37546
    ✔ test_Gas_CanTransferEmpty()
R08 currency.canIssue.funded 44471
    ✔ test_Gas_CanIssueFunded()
R08 currency.canIssue.empty 44471
    ✔ test_Gas_CanIssueEmpty()

  test/Gas.t.sol:GasShareTest
R08 share.transfer.funded 45775
R08 share.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 share.transferFrom.funded 60321
R08 share.transferFrom.funded.oz 21502
    ✔ test_Gas_TransferFromFunded()
R08 share.transferFrom.empty 77421
R08 share.transferFrom.empty.oz 38602
    ✔ test_Gas_TransferFromEmpty()
R08 share.transfer.empty 62875
R08 share.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 share.setPolicy.update 28113
    ✔ test_Gas_SetPolicy()
R08 share.redeem.partial 25246
R08 share.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 share.redeem.full 25246
R08 share.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 share.issue.funded 48191
R08 share.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 share.issue.empty 102451
R08 share.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 share.canTransfer.funded 37506
    ✔ test_Gas_CanTransferFunded()
R08 share.canTransferFrom.funded 48735
    ✔ test_Gas_CanTransferFromFunded()
R08 share.canTransferFrom.empty 48735
    ✔ test_Gas_CanTransferFromEmpty()
R08 share.canTransfer.empty 37506
    ✔ test_Gas_CanTransferEmpty()
R08 share.canIssue.funded 26055
    ✔ test_Gas_CanIssueFunded()
R08 share.canIssue.empty 26055
    ✔ test_Gas_CanIssueEmpty()

  test/Fix1.t.sol:Fix1Test
    ✔ test_SubmitRejectsTreasuryChangedSinceQuote()
    ✔ test_SubmitRejectsStaleVersionForEitherToken()
    ✔ test_SameVersionDifferentContentChangesTermsAndRejectsStaleQuote()
    ✔ test_RecredentialInvalidatesOwnerAndSpenderAllowances()
    ✔ test_MarketRequiresExclusionAndZeroInitialBalances()
    ✔ test_MarketCannotBeCredentialedOrReceiveProjectTokens()
    ✔ test_ExcludedMarketRetainsAllowanceAndAdminHandover()

  test/Reserve.t.sol:ReserveFuzzTest
    ✔ testFuzz_IssuanceRespectsCoverage(uint256,uint256,uint256,uint256,uint256,uint256,uint32) (runs: 1000)

  test/Policies.t.sol:PoliciesTest
    ✔ test_ValidTransfer_AfterLockup()
    ✔ test_TransferFrom_LockupCapPauseExpiryAllowance()
    ✔ test_TransferFrom_EnforcesSameGuards()
    ✔ test_SupplyLimit_NoPanic()
    ✔ test_SeparatedRoles()
    ✔ test_RevertWhen_ZeroIssue_LockUnchanged()
    ✔ test_RevertWhen_SenderRevoked_BalanceKept()
    ✔ test_RevertWhen_RecipientNotApproved()
    ✔ test_RevertWhen_RecipientGroupNotAllowed()
    ✔ test_RevertWhen_Paused()
    ✔ test_RevertWhen_NonRoleCallsAdminFunctions()
    ✔ test_RevertWhen_NonRegistrarIssuesCredential()
    ✔ test_RevertWhen_NonIssuerIssues()
    ✔ test_RevertWhen_NonAdminSetsPolicy()
    ✔ test_RevertWhen_LockupActive()
    ✔ test_RevertWhen_IssueToUnapproved()
    ✔ test_RevertWhen_IssueToGroupNotAllowed()
    ✔ test_RevertWhen_InvalidPolicy()
    ✔ test_RevertWhen_CredentialExpiryInvalid()
    ✔ test_RevertWhen_CredentialExpired()
    ✔ test_RevertWhen_ConcentrationExceeded_Transfer()
    ✔ test_RevertWhen_ConcentrationExceeded_Issue()
    ✔ test_RedeemRevokedHolder_ClampsLock()
    ✔ test_PolicyVersionIncrements()
    ✔ test_LoweringCap_BlocksEntryOnly()
    ✔ test_Lockup_SecondaryReceiptIsFree()
    ✔ test_Lockup_NewIssueExtendsWholeLock()
    ✔ test_Jurisdiction_GestorWidensPolicy()
    ✔ test_InvalidAddressReason()
    ✔ test_Events()
    ✔ test_Currency_AcceptsBothGroups()
    ✔ test_CapComparison_ExactAndAbove()
    ✔ test_CanTransferFrom_AllowanceExactAndInfinite()

  test/Reserve.t.sol:ReserveTest
    ✔ test_ZeroReserveAccepted()
    ✔ test_SpecExample_Issue5000Passes_5000_01Fails()
    ✔ test_RevokeAttestation_BlocksIssuance_OldStaysInvalid()
    ✔ test_RevertWhen_WrongToken()
    ✔ test_RevertWhen_WrongSigner_Or_RevokedAttestor()
    ✔ test_RevertWhen_WrongChainOrVerifyingContract()
    ✔ test_RevertWhen_ValidityTooLong()
    ✔ test_RevertWhen_TokenNotContract()
    ✔ test_RevertWhen_TamperedReserve()
    ✔ test_RevertWhen_SequenceGapTooLarge()
    ✔ test_RevertWhen_ReplayedAttestation()
    ✔ test_RevertWhen_OldSequenceAfterNewer()
    ✔ test_RevertWhen_NonRoleChangesReserveGovernance()
    ✔ test_RevertWhen_MalformedOrMalleableSignature()
    ✔ test_RevertWhen_IssuedAtGoesBackwards()
    ✔ test_RevertWhen_FutureRedeemedMark_EvenAfterCounterCatchesUp()
    ✔ test_RevertWhen_FutureMarkWithMaxReserve()
    ✔ test_RevertWhen_FutureIssuedAt()
    ✔ test_RevertWhen_AnySignedFieldMutated()
    ✔ test_RevertWhen_AlreadyExpired()
    ✔ test_RedemptionAfterSnapshot_DeductedFromReserve()
    ✔ test_RaisingK_EntersRestrictedMode_TransfersContinue()
    ✔ test_NotConfigured_And_NoAttestation()
    ✔ test_MinCoverage_BoundsAndRounding()
    ✔ test_ExpiredAttestationBlocksIssuance_NoIntermediateTx()
    ✔ test_Events()
    ✔ test_DigestMatchesIndependentEip712()
    ✔ test_Deficit_ReturnToNormalOnlyWithSufficientValidAttestation()
    ✔ test_Deficit_RecordedAndBlocksIssuance_TransfersAndRedeemWork()
    ✔ test_CoverageMath_512BitBoundaries()
    ✔ test_ConcurrentIssuance_SameBlock_SecondFails()

  test/Invariant.t.sol:InvariantTest
    ✔ invariant_SupplyMatchesNetIssuance() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoGuardBypass() (runs: 64)
    ✔ invariant_LockMatchesModel() (runs: 64)
    ✔ invariant_Conservation() (runs: 64)
    ✔ invariant_Concentration() (runs: 64)
    ✔ invariant_ActiveRawLockFitsBalance() (runs: 64)

  test/Market.t.sol:MarketTest
    ✔ test_UnknownIds()
    ✔ test_SpecExample_HappyPath()
    ✔ test_SelfTradeRejected()
    ✔ test_Replay_DoubleAcceptReverts()
    ✔ test_Reentrancy_Blocked()
    ✔ test_ProposalAboveAsk_SellerPicksBest()
    ✔ test_PriceBelowAskRejected()
    ✔ test_PolicyVersionChanged_BlocksPendingProposal()
    ✔ test_OnlySellerAccepts()
    ✔ test_OfferPostedEventCarriesHash()
    ✔ test_MarketCannotBeFeeRecipient()
    ✔ test_Listing_RejectsNonCurrency()
    ✔ test_Ineligible_TokenPausedAndBuyerLockup()
    ✔ test_Ineligible_SellerWrongGroupForBrl()
    ✔ test_Ineligible_SellerRevokedAfterPosting()
    ✔ test_Ineligible_FeeRecipientNotApproved()
    ✔ test_Ineligible_BuyerWrongGroupForAsset()
    ✔ test_Ineligible_BuyerWithoutCredential()
    ✔ test_HashDomain_ChainAndInstance()
    ✔ test_Fee_ZeroSkipsFeeLeg()
    ✔ test_Fee_UpperBoundAndRole()
    ✔ test_Fee_RoundingRaisesEffectiveRateAfterProposal()
    ✔ test_Fee_RaisedAfterProposal_MaxFeeProtects()
    ✔ test_Fee_NominalLimitWithOneCentGross()
    ✔ test_Fee_ExactGross_MaxBps()
    ✔ test_Fee_AndGross_RoundUp()
    ✔ test_FeeRecipientIsPartyRejected()
    ✔ test_FeeRecipientFrozenAtProposal()
    ✔ test_Expiry_ProposalBoundary()
    ✔ test_Expiry_OfferBoundary()
    ✔ test_Expiry_InvalidValues()
    ✔ test_Events()
    ✔ test_ChangedTerms_Rejected()
    ✔ test_CancelWorksWhilePaused()
    ✔ test_CancelRequiresMatchingHash()
    ✔ test_CancelProposal()
    ✔ test_CancelOffer()
    ✔ test_CancelAfterExecution_Reverts()
    ✔ test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack()
    ✔ test_Atomic_SellerLacksCurrencyOrAllowance()
    ✔ test_Atomic_LyingTokenRejected()
    ✔ test_Atomic_BuyerLacksBrlForPayment()
    ✔ test_Atomic_BuyerLacksBrlForFeeOnly()
    ✔ test_Atomic_BuyerAllowanceShort()
    ✔ test_AmountTooLarge()
    ✔ test_Admission_LyingTokenRejectedOnBothSides()
    ✔ test_Admin_ListingPauseAndInputs()
    ✔ testFuzz_SettlementConservesBothTokens(uint128,uint128,uint16) (runs: 1000)
    ✔ testFuzz_SettledOfferNeverSettlesAgain(uint8,bytes32,uint8,uint32) (runs: 1000)
    ✔ testFuzz_PreviewMatchesExecution(uint256,uint256,uint256,uint8,uint256) (runs: 1000)

  test/SettlementRollback.t.sol:SettlementRollbackTest
    ✔ testFuzz_RollbackAfterPaymentTokenFailure(uint128,uint128,bool) (runs: 1000)

  test/MarketInvariant.t.sol:MarketInvariantTest
Bound result 10000
Bound result 585
Bound result 1
Bound result 0
Bound result 1
Bound result 1
Bound result 1
    ✔ test_HandlerSettlesAndBlocksReplay()
    ✔ invariant_SettlementDeltasMatchModel() (runs: 64)
    ✔ invariant_NoDoubleSettlement() (runs: 64)
    ✔ invariant_MarketHoldsNothing() (runs: 64)
    ✔ invariant_ExecutedMatchesModel() (runs: 64)
    ✔ invariant_Conservation() (runs: 64)

  test/Fuzz.t.sol:FuzzTest
    ✔ testFuzz_CanTransferMatchesExecution(uint8,uint8,uint256,uint32) (runs: 1000)
    ✔ testFuzz_CanTransferFromMatchesExecution(uint8,uint8,uint256,uint256,uint32) (runs: 1000)

  test/Reserve.t.sol:ReserveInvariantTest
    ✔ test_HandlerReachesAllOutcomes()
    ✔ invariant_SupplyMatchesModel() (runs: 64)
    ✔ invariant_OracleAndTokenAgree() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoUncoveredIssuance() (runs: 64)
    ✔ invariant_MultiWalletConservation() (runs: 64)
    ✔ invariant_IssuanceAlwaysCovered() (runs: 64)


  189 passing
```
