# Implementação de infraestrutura

Rodada do Codex para revisão adversarial do Claude. O ensaio foi local e usou a chain ID 31337. A coleta de evidências na chain ID 11155111 depende de autorização.

## Arquivos e decisões

| Área | Arquivos e comportamento |
|---|---|
| Planejamento | `docs/integracao-servicos.md` cobre R01–R11, os 12 itens da SPEC 14, limites, segredos, autorizações e evidências R02. |
| Configuração | `.env.example` e `.gitignore`. O ambiente real e os parâmetros locais estão ignorados. Os plugins já presentes no manifesto e no lockfile foram reutilizados. |
| Hardhat | `contracts/hardhat.config.ts` e `contracts/scripts/lib/*-gate.ts`. Configuração Sepolia 11155111, verificação Etherscan, keystore, conexão de auditoria sem chaves e confirmação em terminal antes de cada envio externo. |
| Ignition | `contracts/ignition/modules/GlinaNexus.ts` e `contracts/ignition/parameters/sepolia.example.json`. Seis contratos, BRL para liquidação e EUR listado. O bootstrap liga oráculos, define cobertura, habilita o mercado e renuncia aos papéis após as concessões. A governança raiz, os operadores e a tesouraria usam endereços distintos. |
| Scripts | `contracts/scripts/{deploy-sepolia,check-deploy,smoke-sepolia}.ts` e `contracts/scripts/lib/`. O check lê as ABIs usando um cliente público e confirma papéis, identidades, versões, cobertura, tesouraria e listagem. O smoke usa carteiras fictícias distintas e grava evidências locais separadas das de Sepolia. |
| CI | `.github/workflows/{ci,nightly,deploy-sepolia}.yml` e `scripts/check-secrets.mjs`. A validação ampliada usa 10.000 execuções por fuzz e 256 sequências de profundidade 100 por invariante. O workflow opcional fica restrito ao preflight protegido. O keystore e a confirmação por transação ficam com o operador. |
| API | `apps/api/{Dockerfile,Dockerfile.dockerignore,railway.json,requirements.txt,server.py}`. Dependências de execução fixadas a partir de `apps/api/.venv` com `pip freeze`. A imagem mantém os caminhos exigidos pelos módulos Python e pelos seletores Solidity, usa usuário sem privilégios e aponta o healthcheck para `/health`. |
| Web | Instruções Vercel para Root Directory `apps/web`. O diretório está na outra branch, então nenhuma configuração adicional de frontend foi necessária neste checkout. |

## Riscos e ordem de autorização

1. Antes de acionar CI paga ou publicar, revise o commit, confirme os limites dos painéis e configure o environment `sepolia` com revisores obrigatórios, restrição de branch e bloqueio de autoaprovação. O dispatch produz apenas evidência do ensaio.
2. Autorize a preparação de carteiras fictícias, cada abastecimento, o uso do Tenderly e o orçamento de gas. Depois aprove o deploy e cada envio interativo. Uma interrupção pode deixar contratos parcialmente configurados; preserve o journal Ignition, confirme recibos e retome com os mesmos parâmetros e deployer.
3. Confira os papéis e endereços a partir do journal. O check testa os endereços configurados e o deployer. A administração raiz pode conceder papéis novamente e o papel de mercado inclui pausa e listagem. Revise a publicação de fontes no Etherscan separadamente.
4. Autorize cada etapa do smoke. O aceite da R02 exige os dois recibos. O JSON mantém evidência parcial se o segundo envio for interrompido. A tentativa deliberada consome gas mesmo revertida. As duas confirmações do script reduzem a chance de usar um bloco transitório. Reveja os links na cadeia canônica ao fechar a R02.
5. Autorize cada publicação Railway/Vercel e o respectivo gasto. A execução hospedada dos workflows e a construção da imagem Docker seguem pendentes de validação. O servidor, o healthcheck ASGI e o CORS foram exercitados localmente. OpenAI e Certora dependem de autorização e das condições documentadas.
6. Aprove a publicação do material final e a submissão. Nenhuma operação externa, compra, alteração de credencial, commit ou push foi realizada nesta rodada.

## Comandos e saídas

Windows, Node 24.18.0, Hardhat 3.23.0, solc 0.8.28 e Python 3.12.10. O sandbox impediu a criação da pasta de configuração do Hardhat em Roaming. Os comandos PowerShell abaixo precederam as execuções em `contracts/` para usar a área Local permitida e o cache existente. Uma execução simultânea de compiladores disputou `compile-cache.json.tmp`. A sequência final executou os comandos de compilação em série.

```powershell
$env:APPDATA = $env:LOCALAPPDATA
$env:HARDHAT_DISABLE_TELEMETRY = 'true'
$env:NO_COLOR = '1'
$env:npm_config_offline = 'true'
```

### `npm run build`

```text
> build
> hardhat build


Compiled 6 Solidity files with solc 0.8.28 (evm target: cancun)
```

### `npx hardhat test solidity`

```text
No contracts to compile

Running Solidity tests

  test/Gas.t.sol:GasSettlementFundedTest
R08 market.threeTransferFrom.funded 103658
R08 market.threeTransferFrom.funded.oz 56079
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.funded 188363
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasSettlementEmptyTest
R08 market.threeTransferFrom.empty 154958
R08 market.threeTransferFrom.empty.oz 107379
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.empty 239663
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasOrdersTest
R08 market.submitProposal.next 132264
    ✔ test_Gas_SubmitNextProposal()
R08 market.submitProposal.first 149364
    ✔ test_Gas_SubmitFirstProposal()
R08 market.postOffer.next 93845
    ✔ test_Gas_PostNextOffer()
R08 market.postOffer.first 110945
    ✔ test_Gas_PostFirstOffer()

  test/Gas.t.sol:GasCurrencyTest
R08 currency.transfer.funded 38990
R08 currency.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 currency.transferFrom.funded 44764
R08 currency.transferFrom.funded.oz 21503
    ✔ test_Gas_TransferFromFunded()
R08 currency.transferFrom.empty 61864
R08 currency.transferFrom.empty.oz 38603
    ✔ test_Gas_TransferFromEmpty()
R08 currency.transfer.empty 56090
R08 currency.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 currency.setPolicy.update 28142
    ✔ test_Gas_SetPolicy()
R08 currency.redeem.partial 47429
R08 currency.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 currency.redeem.full 47429
R08 currency.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 currency.issue.funded 62462
R08 currency.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 currency.issue.empty 116722
R08 currency.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 currency.canTransfer.funded 30762
    ✔ test_Gas_CanTransferFunded()
R08 currency.canTransferFrom.funded 33318
    ✔ test_Gas_CanTransferFromFunded()
R08 currency.canTransferFrom.empty 33318
    ✔ test_Gas_CanTransferFromEmpty()
R08 currency.canTransfer.empty 30762
    ✔ test_Gas_CanTransferEmpty()
R08 currency.canIssue.funded 40068
    ✔ test_Gas_CanIssueFunded()
R08 currency.canIssue.empty 40068
    ✔ test_Gas_CanIssueEmpty()

  test/Gas.t.sol:GasRegistryOracleTest
R08 identity.revoke.present 11858
    ✔ test_Gas_RevokeCredential()
R08 identity.revoke.absent 9058
    ✔ test_Gas_RevokeAbsentCredential()
R08 identity.issue.renew 12938
    ✔ test_Gas_RenewCredential()
R08 oracle.submit.renew 44048
    ✔ test_Gas_RenewAttestation()
R08 identity.issue.new 30038
    ✔ test_Gas_IssueNewCredential()
R08 oracle.submit.first 78248
    ✔ test_Gas_FirstAttestation()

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
    ✔ test_Fee_RaisedAfterProposal_MaxFeeProtects()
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
    ✔ test_Admin_ListingPauseAndInputs()
    ✔ testFuzz_SettlementConservesBothTokens(uint128,uint128,uint16) (runs: 1000)
    ✔ testFuzz_SettledOfferNeverSettlesAgain(uint8,bytes32,uint8,uint32) (runs: 1000)
    ✔ testFuzz_PreviewMatchesExecution(uint256,uint256,uint256,uint8,uint256) (runs: 1000)

  test/Invariant.t.sol:InvariantTest
    ✔ invariant_SupplyMatchesNetIssuance() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoGuardBypass() (runs: 64)
    ✔ invariant_LockMatchesModel() (runs: 64)
    ✔ invariant_Conservation() (runs: 64)
    ✔ invariant_Concentration() (runs: 64)

  test/Reserve.t.sol:ReserveFuzzTest
    ✔ testFuzz_IssuanceRespectsCoverage(uint256,uint256,uint256,uint256,uint256,uint256,uint32) (runs: 1000)

  test/Gas.t.sol:GasShareTest
R08 share.transfer.funded 38969
R08 share.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 share.transferFrom.funded 44727
R08 share.transferFrom.funded.oz 21502
    ✔ test_Gas_TransferFromFunded()
R08 share.transferFrom.empty 61827
R08 share.transferFrom.empty.oz 38602
    ✔ test_Gas_TransferFromEmpty()
R08 share.transfer.empty 56069
R08 share.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 share.setPolicy.update 28113
    ✔ test_Gas_SetPolicy()
R08 share.redeem.partial 25224
R08 share.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 share.redeem.full 25224
R08 share.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 share.issue.funded 43777
R08 share.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 share.issue.empty 98037
R08 share.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 share.canTransfer.funded 30722
    ✔ test_Gas_CanTransferFunded()
R08 share.canTransferFrom.funded 33225
    ✔ test_Gas_CanTransferFromFunded()
R08 share.canTransferFrom.empty 33225
    ✔ test_Gas_CanTransferFromEmpty()
R08 share.canTransfer.empty 30722
    ✔ test_Gas_CanTransferEmpty()
R08 share.canIssue.funded 21641
    ✔ test_Gas_CanIssueFunded()
R08 share.canIssue.empty 21641
    ✔ test_Gas_CanIssueEmpty()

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

  test/Fuzz.t.sol:FuzzTest
    ✔ testFuzz_CanTransferMatchesExecution(uint8,uint8,uint256,uint32) (runs: 1000)
    ✔ testFuzz_CanTransferFromMatchesExecution(uint8,uint8,uint256,uint256,uint32) (runs: 1000)

  test/Reserve.t.sol:ReserveInvariantTest
    ✔ test_HandlerReachesAllOutcomes()
    ✔ invariant_SupplyMatchesModel() (runs: 64)
    ✔ invariant_OracleAndTokenAgree() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoUncoveredIssuance() (runs: 64)
    ✔ invariant_IssuanceAlwaysCovered() (runs: 64)


  176 passing
```

### `npx hardhat ignition deploy ignition/modules/GlinaNexus.ts`

```text
You are running Hardhat Ignition against an in-process instance of Hardhat Network.
This will execute the deployment, but the results will be lost.
You can use --network <network-name> to deploy to a different network.

Hardhat Ignition starting for [ GlinaNexus ]...
Hardhat Ignition 🚀

Deploying [ GlinaNexus ]

Batch #1
  Executing GlinaNexus#IdentityRegistry...
  Executing GlinaNexus#ReserveOracle...
  Executed GlinaNexus#IdentityRegistry
  Executed GlinaNexus#ReserveOracle

Batch #2
  Executing GlinaNexus#BRL...
  Executing GlinaNexus#EUR...
  Executing GlinaNexus#identity_grant_admin...
  Executing GlinaNexus#identity_grant_REGISTRAR_ROLE...
  Executing GlinaNexus#oracle_grant_admin...
  Executing GlinaNexus#oracle_grant_ATTESTOR_ROLE...
  Executing GlinaNexus#RestrictedShare...
  Executed GlinaNexus#BRL
  Executed GlinaNexus#EUR
  Executed GlinaNexus#RestrictedShare
  Executed GlinaNexus#identity_grant_REGISTRAR_ROLE
  Executed GlinaNexus#identity_grant_admin
  Executed GlinaNexus#oracle_grant_ATTESTOR_ROLE
  Executed GlinaNexus#oracle_grant_admin

Batch #3
  Executing GlinaNexus#brl_grant_admin...
  Executing GlinaNexus#brl_grant_ISSUER_ROLE...
  Executing GlinaNexus#brl_grant_PAUSER_ROLE...
  Executing GlinaNexus#brl_grant_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#brl_grant_REDEEMER_ROLE...
  Executing GlinaNexus#BRL.setMinCoverage...
  Executing GlinaNexus#BRL.setReserveOracle...
  Executing GlinaNexus#eur_grant_admin...
  Executing GlinaNexus#eur_grant_ISSUER_ROLE...
  Executing GlinaNexus#eur_grant_PAUSER_ROLE...
  Executing GlinaNexus#eur_grant_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#eur_grant_REDEEMER_ROLE...
  Executing GlinaNexus#EUR.setMinCoverage...
  Executing GlinaNexus#EUR.setReserveOracle...
  Executing GlinaNexus#identity_renounce_REGISTRAR_ROLE...
  Executing GlinaNexus#oracle_renounce_admin...
  Executing GlinaNexus#SecondaryMarket...
  Executing GlinaNexus#share_grant_admin...
  Executing GlinaNexus#share_grant_ISSUER_ROLE...
  Executing GlinaNexus#share_grant_PAUSER_ROLE...
  Executing GlinaNexus#share_grant_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#share_grant_REDEEMER_ROLE...
  Executed GlinaNexus#BRL.setMinCoverage
  Executed GlinaNexus#BRL.setReserveOracle
  Executed GlinaNexus#EUR.setMinCoverage
  Executed GlinaNexus#EUR.setReserveOracle
  Executed GlinaNexus#SecondaryMarket
  Executed GlinaNexus#brl_grant_ISSUER_ROLE
  Executed GlinaNexus#brl_grant_PAUSER_ROLE
  Executed GlinaNexus#brl_grant_POLICY_ADMIN_ROLE
  Executed GlinaNexus#brl_grant_REDEEMER_ROLE
  Executed GlinaNexus#brl_grant_admin
  Executed GlinaNexus#eur_grant_ISSUER_ROLE
  Executed GlinaNexus#eur_grant_PAUSER_ROLE
  Executed GlinaNexus#eur_grant_POLICY_ADMIN_ROLE
  Executed GlinaNexus#eur_grant_REDEEMER_ROLE
  Executed GlinaNexus#eur_grant_admin
  Executed GlinaNexus#identity_renounce_REGISTRAR_ROLE
  Executed GlinaNexus#oracle_renounce_admin
  Executed GlinaNexus#share_grant_ISSUER_ROLE
  Executed GlinaNexus#share_grant_PAUSER_ROLE
  Executed GlinaNexus#share_grant_POLICY_ADMIN_ROLE
  Executed GlinaNexus#share_grant_REDEEMER_ROLE
  Executed GlinaNexus#share_grant_admin

Batch #4
  Executing GlinaNexus#brl_renounce_ISSUER_ROLE...
  Executing GlinaNexus#brl_renounce_PAUSER_ROLE...
  Executing GlinaNexus#brl_renounce_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#brl_renounce_REDEEMER_ROLE...
  Executing GlinaNexus#eur_renounce_ISSUER_ROLE...
  Executing GlinaNexus#eur_renounce_PAUSER_ROLE...
  Executing GlinaNexus#eur_renounce_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#eur_renounce_REDEEMER_ROLE...
  Executing GlinaNexus#identity_renounce_admin...
  Executing GlinaNexus#market_grant_admin...
  Executing GlinaNexus#market_grant_FEE_ADMIN_ROLE...
  Executing GlinaNexus#market_grant_MARKET_ADMIN_ROLE...
  Executing GlinaNexus#SecondaryMarket.setAssetListed...
  Executing GlinaNexus#share_renounce_ISSUER_ROLE...
  Executing GlinaNexus#share_renounce_PAUSER_ROLE...
  Executing GlinaNexus#share_renounce_POLICY_ADMIN_ROLE...
  Executing GlinaNexus#share_renounce_REDEEMER_ROLE...
  Executed GlinaNexus#SecondaryMarket.setAssetListed
  Executed GlinaNexus#brl_renounce_ISSUER_ROLE
  Executed GlinaNexus#brl_renounce_PAUSER_ROLE
  Executed GlinaNexus#brl_renounce_POLICY_ADMIN_ROLE
  Executed GlinaNexus#brl_renounce_REDEEMER_ROLE
  Executed GlinaNexus#eur_renounce_ISSUER_ROLE
  Executed GlinaNexus#eur_renounce_PAUSER_ROLE
  Executed GlinaNexus#eur_renounce_POLICY_ADMIN_ROLE
  Executed GlinaNexus#eur_renounce_REDEEMER_ROLE
  Executed GlinaNexus#identity_renounce_admin
  Executed GlinaNexus#market_grant_FEE_ADMIN_ROLE
  Executed GlinaNexus#market_grant_MARKET_ADMIN_ROLE
  Executed GlinaNexus#market_grant_admin
  Executed GlinaNexus#share_renounce_ISSUER_ROLE
  Executed GlinaNexus#share_renounce_PAUSER_ROLE
  Executed GlinaNexus#share_renounce_POLICY_ADMIN_ROLE
  Executed GlinaNexus#share_renounce_REDEEMER_ROLE

Batch #5
  Executing GlinaNexus#brl_renounce_admin...
  Executing GlinaNexus#eur_renounce_admin...
  Executing GlinaNexus#market_renounce_FEE_ADMIN_ROLE...
  Executing GlinaNexus#market_renounce_MARKET_ADMIN_ROLE...
  Executing GlinaNexus#share_renounce_admin...
  Executed GlinaNexus#brl_renounce_admin
  Executed GlinaNexus#eur_renounce_admin
  Executed GlinaNexus#market_renounce_FEE_ADMIN_ROLE
  Executed GlinaNexus#market_renounce_MARKET_ADMIN_ROLE
  Executed GlinaNexus#share_renounce_admin

Batch #6
  Executing GlinaNexus#market_renounce_admin...
  Executed GlinaNexus#market_renounce_admin

[ GlinaNexus ] successfully deployed 🚀

Deployed Addresses

GlinaNexus#IdentityRegistry - 0x5FbDB2315678afecb367f032d93F642f64180aa3
GlinaNexus#ReserveOracle - 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
GlinaNexus#BRL - 0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0
GlinaNexus#EUR - 0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9
GlinaNexus#RestrictedShare - 0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9
GlinaNexus#SecondaryMarket - 0x0DCd1Bf9A1b36cE34237eEaFef220932846BCD82
```

### `npx hardhat run scripts/check-deploy.ts`

```text
Check OK | 6 contratos | papéis separados, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL/EUR.
```

### `node scripts/smoke-sepolia.ts`

```text
Check OK | 6 contratos | papéis separados, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL/EUR.
Credencial fictícia | carteira=0xa0Ee7A142d267C1f36714E4a8F75612F20a79720 grupo=1 expira=1795960210
Envio | etapa=Credencial tx=0xe5ce446b37780df0d64f78ad32f7fe477b12ae0681bcafdc0e9ac9f2aec01479
Recibo | etapa=Credencial status=success bloco=55 gas=48910
Credencial fictícia | carteira=0xBcd4042DE499D14e55001CcbB24a551F3b954096 grupo=1 expira=1795960210
Envio | etapa=Credencial tx=0xbb7121f99213402557c23e66be1274937e3f17050666b5ce456ac1968ac74aae
Recibo | etapa=Credencial status=success bloco=56 gas=48898
Emissão fictícia | carteira=0xa0Ee7A142d267C1f36714E4a8F75612F20a79720 cotas=10
Envio | etapa=Emissão tx=0xfdface53683cdbd37d4b17480546ce8fce0dfa98f6292ca91d448bce847eaf54
Recibo | etapa=Emissão status=success bloco=57 gas=88949
canTransfer | etapa=success permitido=true reason=0
Envio | etapa=success tx=0xc9df6634a5dc0f8aa1a1381a5347abcfd1f691af8e1b2e69997a6cb1c8a19f67
Recibo | etapa=success status=success bloco=58 gas=74690
canTransfer | etapa=failure permitido=false reason=3
Envio | etapa=failure tx=0x917ec191551bdbe2877d8bccf7dfd1fbf6030ad1c44c5236b1088108a9d539a1
Recibo | etapa=failure status=reverted bloco=59 gas=36817
Evidências | deployments/local-evidencias.json
```

### `node scripts/deploy-sepolia.ts`

```text
Check OK | 6 contratos | papéis separados, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL/EUR.
Simulação local | endereços implantados {
  identity: '0x5FbDB2315678afecb367f032d93F642f64180aa3',
  share: '0xDc64a140Aa3E981100a9becA4E685f962f0cF6C9',
  brl: '0x9fE46736679d2D9a65F0992F2272dE9f3c7fa6e0',
  eur: '0xCf7Ed3AccA5a467e9e704C703E8D87F634fB0Fc9',
  oracle: '0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512',
  market: '0x0DCd1Bf9A1b36cE34237eEaFef220932846BCD82'
}
```

### Asserções dos bloqueios e do JSON R02 em processo

```text
Gate | conexao sem confirmacao bloqueada.
Gate | parametros vazios recusados.
Gate | chave em variavel de ambiente bloqueada.
Gate | envio sem TTY e envio em conexao de leitura bloqueados.
JSON R02 local | chain 31337 e dois recibos distintos.
```

### Economics com `python -m pytest --basetemp twin/out/infra-pytest`

```text
........................................................................ [ 50%]
......................................................................   [100%]
142 passed in 13.38s
```

### API com `python -m pytest -q --basetemp ../.tmp-infra-api`

```text
............................................................             [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Joao Victor\.openclaw\glina-infra\apps\api\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
60 passed, 1 warning in 6.83s
```

### Servidor ASGI com TestClient

```text
C:\Users\Joao Victor\.openclaw\glina-infra\apps\api\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
GET /health 200 {'status': 'ok'}
CORS http://localhost:3000 200
CORS https://demo.example 200
CORS https://other.example 400
POST /explain e /quote: 200
```

### Trecho de `npx hardhat test solidity` com `GLINA_NIGHTLY=yes`

```text
    ✔ invariant_SupplyMatchesNetIssuance() (runs: 256)
    ✔ invariant_NoWrongRejection() (runs: 256)
    ✔ invariant_NoGuardBypass() (runs: 256)
    ✔ invariant_LockMatchesModel() (runs: 256)
    ✔ invariant_Conservation() (runs: 256)
    ✔ invariant_Concentration() (runs: 256)
    ✔ testFuzz_CanTransferMatchesExecution(uint8,uint8,uint256,uint32) (runs: 10000)
    ✔ testFuzz_CanTransferFromMatchesExecution(uint8,uint8,uint256,uint256,uint32) (runs: 10000)
    ✔ invariant_SettlementDeltasMatchModel() (runs: 256)
    ✔ invariant_NoDoubleSettlement() (runs: 256)
    ✔ invariant_MarketHoldsNothing() (runs: 256)
    ✔ invariant_ExecutedMatchesModel() (runs: 256)
    ✔ invariant_Conservation() (runs: 256)
    ✔ testFuzz_IssuanceRespectsCoverage(uint256,uint256,uint256,uint256,uint256,uint256,uint32) (runs: 10000)
    ✔ testFuzz_SettlementConservesBothTokens(uint128,uint128,uint16) (runs: 10000)
    ✔ testFuzz_SettledOfferNeverSettlesAgain(uint8,bytes32,uint8,uint32) (runs: 10000)
    ✔ testFuzz_PreviewMatchesExecution(uint256,uint256,uint256,uint8,uint256) (runs: 10000)
    ✔ invariant_SupplyMatchesModel() (runs: 256)
    ✔ invariant_OracleAndTokenAgree() (runs: 256)
    ✔ invariant_NoWrongRejection() (runs: 256)
    ✔ invariant_NoUncoveredIssuance() (runs: 256)
    ✔ invariant_IssuanceAlwaysCovered() (runs: 256)
  176 passing
```

### `python -m glina_econ.twin --config twin/config_default.json --out twin/out/infra-verificacao`

```text
Dados 100% sintéticos. Tarifa C calibrada: 12.0000% com 8 sementes.
Dados 100% sintéticos. 48 linhas de avaliação central gravadas em twin\out\infra-verificacao. Tempo total: 62.29 s.
```

### Comparação byte a byte com os CSVs versionados

```text
bruto.csv: identico ao CSV versionado
calibracao.csv: identico ao CSV versionado
estresse.csv: identico ao CSV versionado
resumo.csv: identico ao CSV versionado
sensibilidade.csv: identico ao CSV versionado
```

### Varredura negativa com valores sintéticos descartados

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
".scanner-infra-fixture":1: hex de 64 caracteres
".scanner-infra-fixture":2: OpenAI
".scanner-infra-fixture":3: Alchemy URL
Varredura local: 110 arquivos de texto, 3 linhas suspeitas.
```

### Validação estática de JSON e Dockerfile

```text
apps/api/railway.json: JSON valido
contracts/ignition/parameters/sepolia.example.json: JSON valido
Dockerfile: CMD exec-form valido
```

### `node scripts/check-secrets.mjs`

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
Varredura local: 111 arquivos de texto, 0 linhas suspeitas.
```

O Git informou que o ignore global do usuário estava inacessível no sandbox. A varredura usou as regras do repositório e terminou com código 0.
