# Verificação do espaço financeiro

> **Estado atual por propriedade:** [Matriz de evidências formais](../verification/matriz-evidencias.md). A matriz lista, para 17 propriedades, a localização no modelo Z3, a regra CVL, o teste Solidity, o código e o rótulo de cada ferramenta, com versão, comando e saída da rodada de 2026-11-28 (918 + 106 consultas Z3, 1030 testes pytest, 189 testes Hardhat nos perfis padrão e deep, mutantes contra Z3 e Solidity). Nenhuma regra CVL foi executada no Prover. [Estrutura indutiva do modelo](../verification/z3/estrutura-indutiva.md) · [Ordem preparada do Prover](../verification/certora/ordem-prover.md) · [Relatório T4](reports/t4-matriz-formal.md)

A SPEC 10.2 distingue os resultados do modelo Z3, as amostras Solidity no Hardhat e os resultados da especificação CVL. Na rodada CVL-2, as 14 configurações passaram com status `compila-local`. A execução incluiu seis cenas e oito variantes com solc 0.8.28 e o typechecker do Certora CLI 8.20.3. As saídas históricas abaixo vêm das rodadas anteriores. A FIX-1 atualizou os modelos e repetiu a verificação local. [SPEC](../SPEC.md) · [Decisões e execução local da rodada CVL-2](reviews/round-cvl2.md) · [Correspondência modelo–código](../verification/z3/correspondencia.md)

| Propriedade e SPEC | Z3 | Fuzz/invariante do Solidity | Certora | Evidência |
|---|---|---|---|---|
| Ω, conservação e emissão líquida, 3.1/3.3 | `Omega/conservacao`, `Omega/emissao_liquida`, `transfer/supply_intacto` → `unsat` | `invariant_Conservation`, `invariant_MultiWalletConservation`, `invariant_SupplyMatchesNetIssuance` | `compila-local` | Hooks de saldo e supply nas cenas `share.conf` e `currency.conf`. |
| Carência, concentração e estado restrito, 3.1–3.3/4.2 | `Omega/trava_ativa`, `carencia`, `toda_entrada_respeita_teto`, `carteira_restrita_sem_entrada` → `unsat`. Trava bruta vencida e teto global após redução → `contraexemplo` no modelo. | `invariant_ActiveRawLockFitsBalance`, `invariant_LockMatchesModel`, `test_LoweringCap_BlocksEntryOnly` | `compila-local` | Guardas independentes e passo da trava ativa. Mutantes de teto e carência compilados. |
| Autorização, jurisdição, pausa e prévias, 3.2–3.4/4.1–4.2 | `autorizacao_jurisdicao_pausa`, `prevalidacao_com_papel_e_prazo` → `unsat`. Prévia de emissão sem papel ou prazo representável → `contraexemplo` no modelo. | `invariant_NoGuardBypass`, `testFuzz_CanTransferMatchesExecution`, `testFuzz_CanTransferFromMatchesExecution` | `compila-local` | Ordem independente do enum `Reason`, divergência de `canIssue` sem papel e variantes de motivo e débito de allowance. |
| Lastro e saída durante déficit, 3.2–3.3/5 | `lastro_apos_emissao`, `bloqueio_em_modo_restrito` → `unsat`. Cobertura global após atualização deficitária → `contraexemplo` no modelo. | `testFuzz_IssuanceRespectsCoverage`, `invariant_IssuanceAlwaysCovered`, `test_Deficit_RecordedAndBlocksIssuance_TransfersAndRedeemWork` | `compila-local` | Duas instâncias de oráculo, fotografia selecionada, rotação, arredondamento para cima, resgate e variante sem cobertura. |
| Atestações, autorização do signatário e replay, 3.3/5 | `replay_sequencia`; `assinatura_dominio` e `atestador` são guardas de entrada do modelo | `test_RevertWhen_ReplayedAttestation` e testes de assinatura em `Reserve.t.sol` | `compila-local` | Sequência por token, revogação, referência EIP-712 e summary ECDSA em `oracle.conf`. |
| Atomicidade, tarifa e ausência de custódia, 3.1/3.3/4.3 | `atomicidade`, `deltas_sem_escrow`, `maxFee`, `taxa_com_arredondamento` → `unsat`. `taxa_efetiva_maxima` → `unsat`. A mutação sem a guarda admite o caso de tarifa de 100%. | `testFuzz_RollbackAfterPaymentTokenFailure`, `test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack`, `invariant_SettlementDeltasMatchModel`, `invariant_MarketHoldsNothing` | `compila-local` | `market.conf` cobre deltas e tarifa efetiva. `settlement.conf` especifica falha na 2ª e na 3ª perna, inclusive rollback de recibo. |
| SEC-1, entrega por token não conforme, 4.3 | Fronteira de confiança do token | `LyingCurrency` em `contracts/test/Market.t.sol` | `compila-local` | `rejectsNonconformingAssetAtAdmission` especifica a recusa na listagem. Solidity também cobre a recusa do BRL no construtor. |
| Termos, versões congeladas e consumo único, 3.3/4.3 | `captura_cotacao`, `termos_congelados`, `versoes_vigentes`, `replay`, `concorrente_bloqueada` → `unsat` | `test_FeeRecipientFrozenAtProposal`, `test_PolicyVersionChanged_BlocksPendingProposal`, `invariant_NoDoubleSettlement`, `test_HashDomain_ChainAndInstance` | `compila-local` | Slots de ofertas e propostas, status derivado do relógio, consumo único e referência para os dois hashes. |
| Governança e credenciais, 3.1–3.3/4.1/5 | `Omega/credenciais_tipadas`, `Omega/politica_valida`, `Omega/k_valido`, `versao_incrementa_modulo` → `unsat` | `test_SeparatedRoles`, `test_RevertWhen_NonRoleCallsAdminFunctions`, `test_RevertWhen_CredentialExpiryInvalid` | `compila-local` | IDs distintos, seletores autorizados para governança e validade durante todo o intervalo da credencial. |
| Privacidade, 3.3/4.1/4.4 | Inspeção estrutural | Inspeção dos campos, parâmetros e eventos de credencial | `especificada` | A credencial contém carteira, grupo opaco, validade e sinal ativo. A semântica de PII e a correlação off-chain ficam fora do modelo. |

## Correspondência por regra CVL

Nomes abreviados abaixo identificam rótulos em [resultado.txt](../verification/z3/resultado.txt). A coluna de testemunhas mapeia os `satisfy` que exercitam os caminhos relevantes. A maioria das consultas `habilitada` do Z3 tem uma testemunha de transição equivalente. Algumas regras novas usam propriedades da implementação que o Z3 abstrai.

| Spec e seção da SPEC | Regras e invariantes CVL | Consulta ou fronteira Z3 | Testemunhas CVL |
|---|---|---|---|
| `AccessControl.spec`, 3.1/3.3/4.1 | `onlyRootAdministersRoles`, `onlyRoleAdministrationChangesMembership`, `grantRequiresRoot`, `revokeRequiresRoot`, `renounceRequiresSelf` | Guardas de papel `administrador_*`, `emissor`, `resgatador`, `registrador`. Hierarquia do AccessControl fora do Z3. | `reachRoleAdministration` |
| `CompliantToken.spec`, 3.1/3.3/4.1 | `supplyEqualsAllBalances`, `supplyEqualsTrackedSum`, `supplyEqualsNetIssuance`, `individualBalanceFitsSupply`, `onlyMovementRoutes` | `base/Omega/conservacao`, `Omega/emissao_liquida`, `Omega/limites_uint`, `supply_intacto`, transições `transfer`, `transferFrom`, `issue`, `redeem` | `reachTransfer`, `reachDelegatedTransfer`, `reachLockedIssue`, `reachRestrictedRedeem` |
| `CompliantToken.spec`, 3.2–3.4/4.2 | `transferChecks`, `delegatedChecks`, `issueChecks`, `issuePreviewEquivalence`, `adminRedeem` | `autorizacao_jurisdicao_pausa`, `carencia`, `folga_supply`, `toda_entrada_respeita_teto`, `prevalidacao_com_papel_e_prazo`, `saida_administrativa` | `reachTransfer`, `reachDelegatedTransfer`, `reachLockedIssue`, `reachRestrictedRedeem`, `reachReducedCap` |
| `CompliantToken.spec`, 3.1–3.3/4.1 | `effectiveLockFitsBalance`, `activeRawLockPreserved`, `wellFormedPolicy`, `policyGovernance`, `pauseGovernance` | `Omega/trava_ativa`, `Omega/politica_valida`, `sem_confisco`, `carteira_restrita_sem_entrada`, `versao_incrementa_modulo`, `pause/habilitada`, `unpause/habilitada` | `reachLockedIssue`, `reachRestrictedRedeem`, `reachReducedCap`, `reachPauseAndResume` |
| `TokenizedCurrency.spec`, 3.1–3.3/5 | `coverageParameterRange`, `redeemedEqualsBurned`, `issueUsesLiveCoverage`, `unconfiguredBlocksIssue`, `redeemIndependentOfReserve`, `redeemCannotWorsenDeficit`, `reserveGovernance` | `Omega/k_valido`, `Omega/emissao_liquida`, `lastro_apos_emissao`, `bloqueio_em_modo_restrito`, `oraculo_configurado`, `redeem/habilitada`, governança de k/oráculo. A desigualdade quantitativa de déficit é adicional ao Z3. | `reachCoveredIssue`, `reachExpiryBoundary`, `reachRedeemDuringDeficit`, `reachDeficitBlocksIssue`, `reachUnconfiguredIssue`, `reachReserveGovernance` |
| `ReserveOracle.spec`, 3.1–3.3/5 | `recordedValidityBound`, `sequenceNeverDecreases`, `successfulSubmissionAdvancesSequence`, `attestationChecks`, `rejectReplay`, `revokePreservesSequence` | `moeda/attest/replay_sequencia`, `validade_maxima`, `Omega/marca_resgate`, `Omega/atestado_no_passado`, transição `revokeAttestation` | `reachDeficitAttestation`, `reachRevokedReplay` |
| `ReserveOracle.spec`, 3.3/5 | `unauthorizedAttestorCannotSubmit`, `exactEip712Domain`, `domainAndTokenSeparation`, `foreignSignatureCannotAuthorize` | `atestador`, `assinatura_dominio`, `ativo_correto`; a codificação e o Keccak são abstraídos pelo Z3 | `reachAttestorAuthorization`, `reachDistinctDomains`, `reachForeignSignature` |
| `IdentityRegistry.spec`, 3.1–3.3/4.1 | `zeroWalletHasNoCredential`, `credentialIssuance`, `credentialRevocation`, `issuedCredentialExpires` | `Omega/credenciais_tipadas`, `credentialIssue/sem_confisco`, `credentialRevoke/sem_confisco`, `warp/titular_elegivel_nao_indutivo`; endereço zero fica fora do domínio Z3 | `reachCredentialAtMaximumValidity`, `reachCredentialExpiry`, `reachRevocation` |
| `SecondaryMarket.spec`, 3.1/3.3/4.3 | `nominalFeeCapped`, `treasuryNotMarket`, `wellFormedOffer`, `wellFormedProposal`, `marketGovernance` | `Omega/taxa_nominal`, `Omega/destinatario_valido`, `Omega/oferta_tipificada`, `Omega/propostas_tipificadas`, transições de governança de mercado | `reachMarketGovernance`, `reachPublishedProposal` |
| `SecondaryMarket.spec`, 3.3/4.3 | `proposalCapturesTerms`, `committedTermsImmutable`, `termsCommitmentEncoding`, `competingProposalCannotConsumeSameOffer`, `cancellationAuthority` | `captura_cotacao`, `termos_congelados`, `hash_termos`, `replay`, `concorrente_bloqueada`, `cancelOffer/habilitada`, `cancelProposal0/habilitada`; codificação de hash fora do Z3 | `reachPublishedProposal`, `reachCompetingProposal`, `reachCancellation` |
| `SecondaryMarket.spec`, 3.1–3.3/4.3 | `acceptIsAtomic`, `marketDoesNotTakeCustody`, `onlySettlementMovesSceneTokens` | `atomicidade`, `deltas_sem_escrow`, `maxFee`, `taxa_com_arredondamento`, `versoes_vigentes`, `Omega/consumo_unico` | `reachSettlementWithFee`, `reachSettlementWithoutFee`, `reachRejectedCommitment`, `reachPublishedProposal` |
| `CompliantToken.spec`, 3.3/4.2 | `approveWritesOnlyChosenAllowance`, `delegatedAllowanceDebit` | Transições `approve` e `transferFrom` | `reachDelegatedTransfer`, `reachIssuePreviewWithoutRole` |
| `TokenizedCurrency.spec`, 3.2/5 | `reserveStatusMatchesSnapshot`, `rotationDiscardsPreviousSnapshot`, `rotationUsesReplacementSnapshot` | Rotação, fotografia vigente e arredondamento de cobertura | `reachCoverageRoundingBoundary` e `satisfy` nas duas regras de rotação |
| `SecondaryMarket.spec`, 3.3/4.3 | `postingGuardsAndFreshSlot`, `proposalGuardsAndFreshSlot`, `rawFieldsDetermineStatus`, `quoteMatchesCeilings`, `previewSettlementMatchesLegs`, `atMostOneExecutedProposalPerOffer` | Estado da ordem e fronteira de tarifa efetiva | `reachPublishedProposal`, `reachCancellation`, `satisfy` de tarifa de um centavo |
| `SettlementScene.spec`, 3.3/4.3 | `lateFailureRollsBack`, `rejectsHonestNoDelivery`, `rejectsNonconformingAssetAtAdmission` | Falha tardia no modelo e fronteira de confiança do token | `satisfy` para falhas tardias injetadas e para a recusa do ativo não conforme na admissão real |

## Z3 e pytest

```powershell
verification\.venv\Scripts\python verification/z3/propriedades.py
verification\.venv\Scripts\python -m pytest verification/z3 --basetemp verification/.pytest-tmp
```

Saída real de uma rodada anterior à FIX-1, com trechos. A rodada de 2026-11-28 produziu `918 consultas: {'sat': 328, 'unsat': 590} | divergências: 0` e regravou a [transcrição integral do solver](../verification/z3/resultado.txt). Os controles de `controles.py` estão em [resultado-controles.txt](../verification/z3/resultado-controles.txt).

```text
Z3 5.4.1 | timeout=10000 ms/consulta | random_seed=0
cota/base/Omega/conservacao: unsat (esperado unsat)
cota/transfer/habilitada: sat (esperado sat)
cota/transfer/sem/origem_prazo: sat (esperado sat)
cota/transfer/supply_intacto: unsat (esperado unsat)
cota/transfer/carencia: unsat (esperado unsat)
cota/issue/toda_entrada_respeita_teto: unsat (esperado unsat)
cota/redeem/Omega/trava_ativa: unsat (esperado unsat)
moeda/issue/lastro_apos_emissao: unsat (esperado unsat)
moeda/issue/bloqueio_em_modo_restrito: unsat (esperado unsat)
moeda/issue/mutacao_resulta_emissao_descoberta: sat (esperado sat)
moeda/attest/replay_sequencia: unsat (esperado unsat)
moeda/attest/cobertura_global_nao_indutiva: sat (esperado sat) | supply=10, reservaNova=5
mercado/submitProposal0/captura_versoes_destinatario: unsat (esperado unsat)
mercado/acceptProposal0/maxFee: unsat (esperado unsat)
mercado/acceptProposal0/taxa_com_arredondamento: unsat (esperado unsat)
mercado/acceptProposal0/atomicidade: unsat (esperado unsat)
mercado/acceptProposal0/falha_perna_3: sat (esperado sat)
mercado/acceptProposal0/sem_rollback_perna_3: sat (esperado sat)
mercado/acceptProposal0/dois_por_cento_efetivo_falso: sat (esperado sat) | gross=1, bps=200, fee=1
812 consultas: {'sat': 288, 'unsat': 524} | divergências: 0
```

```text
platform win32 -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0
plugins: hypothesis-6.170.23
collected 812 items
============================ 812 passed in 11.88s =============================
```

As consultas `base/Omega` refutam a negação no estado do construtor e as consultas `<transição>/Omega` verificam a preservação em um passo. `habilitada` registra uma testemunha por ação. `sem/<guarda>` remove a guarda e força a violação. Quando a remoção isolada é `unsat`, as demais condições já implicam a guarda. Exemplos incluem o limite de supply da moeda implicado pela cobertura representável e checagens repetidas entre pernas. Guardas repetidas relevantes também são removidas em conjunto para isolar a falha. O pytest falha em qualquer divergência, inclusive `unknown`.

O launcher original da `.venv` retornou `No Python at ...PythonSoftwareFoundation.Python.3.12...\python.exe`. Para rodar os dois comandos, o campo `home` de `verification/.venv/pyvenv.cfg` foi apontado temporariamente para o Python 3.12.14 local de `.cache/codex-runtimes/codex-primary-runtime/dependencies/python` e depois restaurado. Os pacotes usados vieram da `.venv` existente.

## Hardhat

Comandos executados em `contracts/`, com cache local de compiladores, npm em modo offline e telemetria desabilitada. Versões usadas: Node 24.18.0, Hardhat 3.23.0, solc 0.8.28 e OpenZeppelin 5.6.1.

```powershell
npx hardhat test solidity
npx hardhat test solidity --test-profile deep
```

| Campanha | Resultado | Fuzz | Invariantes | Tempo de parede |
|---|---:|---:|---:|---:|
| Suíte original | 176 passing | 1.000 por propriedade | 64 sequências, profundidade 50 | 20,39 s em chamada local direta do mesmo CLI |
| Padrão final | 180 passing | 7 × 1.000 | 18 propriedades reportadas com 64 runs, profundidade configurada 50 | 22,41 s |
| Deep final | 180 passing | 7 × 10.000 | 18 propriedades reportadas com 256 runs, profundidade configurada 100 | 23,89 s |

Semente de fuzz padrão do Hardhat: `0x7727ea51af0441c20da14dcd68a15dac8c9ebd589c5be8fa8c87c1d3720450bc`. Semente explícita do deep, com um worker: `0x501f9d6ffeb87ba96742e8dd2ae60f5c2adc6b478ea59f97a1c1f62211281028`. A configuração instalada expõe semente em `fuzz` e não expõe uma semente independente de `invariant`. O relatório mostra runs por propriedade e a profundidade vem do perfil. A contagem de 18 linhas não mede sequências distintas ou o total de chamadas efetivamente realizadas.

Trechos reais de stdout, primeiro do padrão e depois do deep.

```text
    ✔ invariant_ActiveRawLockFitsBalance() (runs: 64)
    ✔ test_Fee_NominalLimitWithOneCentGross()
    ✔ testFuzz_RollbackAfterPaymentTokenFailure(uint128,uint128,bool) (runs: 1000)
    ✔ invariant_MultiWalletConservation() (runs: 64)
  180 passing
```

```text
    ✔ testFuzz_IssuanceRespectsCoverage(uint256,uint256,uint256,uint256,uint256,uint256,uint32) (runs: 10000)
    ✔ testFuzz_CanTransferMatchesExecution(uint8,uint8,uint256,uint32) (runs: 10000)
    ✔ testFuzz_CanTransferFromMatchesExecution(uint8,uint8,uint256,uint256,uint32) (runs: 10000)
    ✔ testFuzz_RollbackAfterPaymentTokenFailure(uint128,uint128,bool) (runs: 10000)
    ✔ invariant_MultiWalletConservation() (runs: 256)
    ✔ invariant_NoDoubleSettlement() (runs: 256)
    ✔ invariant_ActiveRawLockFitsBalance() (runs: 256)
    ✔ test_Fee_NominalLimitWithOneCentGross()
    ✔ testFuzz_SettlementConservesBothTokens(uint128,uint128,uint16) (runs: 10000)
    ✔ testFuzz_SettledOfferNeverSettlesAgain(uint8,bytes32,uint8,uint32) (runs: 10000)
    ✔ testFuzz_PreviewMatchesExecution(uint256,uint256,uint256,uint8,uint256) (runs: 10000)
  180 passing
```

## Escopo das conclusões

O Z3 verifica a consistência do modelo abstrato. Resultados do Solidity no Hardhat cobrem amostras finitas. A correspondência descreve a projeção finita, a aritmética, o relógio e as premissas de commit e governança. [Correspondência modelo–código](../verification/z3/correspondencia.md).

A compilação local valida a integração do código com a sintaxe e os tipos do CVL. Propriedades, testemunhas de alcançabilidade e capacidade de detectar mutantes dependem dos resultados do Prover. [Cenas, hipóteses e matriz de mutantes](../verification/certora/README.md) · [Saídas reais da CVL-2](reviews/round-cvl2.md)

A FIX-1 acrescenta admissão por bytecode, compromissos de cotação, teto efetivo da tarifa, exclusão do mercado e gerações de allowance ao Z3. Os resultados da rodada estão no [relatório FIX-1](reviews/build-fix1.md) e as projeções na [correspondência atual](../verification/z3/correspondencia.md).
