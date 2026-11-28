# Verificação do espaço financeiro

Base de código `e6bcd6e`, com a implementação de verificação desta rodada no diretório de trabalho. O código em `contracts/src` é o da base. A SPEC 10.2 distingue prova do modelo Z3, amostragem do Solidity no Hardhat e propriedades especificadas em CVL. O Certora Prover aguarda acesso.

| Propriedade | Z3 | Solidity amostrado | Certora especificado, sem execução | Hipóteses e limites |
|---|---|---|---|---|
| Conservação e emissão líquida | `base/Omega/conservacao`, `Omega/emissao_liquida`, `transfer/supply_intacto` → `unsat` | `invariant_Conservation`, `invariant_MultiWalletConservation`, `invariant_SupplyMatchesNetIssuance` | `supplyEqualsAllBalances`, `issueChecks`, `adminRedeem` | Soma sobre todas as carteiras do modelo finito e sobre os atores financiados nos handlers. |
| Autorização, jurisdição e pausa | `autorizacao_jurisdicao_pausa` → `unsat`. Mutações de origem, destino, prazo e grupo → `sat` nos caminhos isolados | `invariant_NoGuardBypass`, `testFuzz_CanTransferFromMatchesExecution`, casos de revogação e expiração | `transferChecks`, `delegatedChecks`, `issueChecks`, `credentialRevocation` | Checagens na execução. Operador delegado precisa de allowance. Resgate administrativo permite sair durante pausa ou revogação. |
| Carência | `Omega/trava_ativa`, `transfer/carencia` → `unsat`. Trava bruta vencida → contraexemplo `sat` | `invariant_ActiveRawLockFitsBalance`, `invariant_LockMatchesModel`, testes de emissões sucessivas e resgate | `activeRawLockPreserved`, `issueChecks`, `adminRedeem` | Trava ativa limitada ao saldo. A carência nasce na emissão e pode ser estendida por novas emissões. |
| Concentração | `toda_entrada_respeita_teto`, `carteira_restrita_sem_entrada` e `entradas_brl_e_ativo` → `unsat`. Redução de teto → `sat` para saldo retido acima do teto | `invariant_Concentration`, `test_LoweringCap_BlocksEntryOnly` | `transferChecks`, `delegatedChecks`, `issueChecks`, `policyGovernance` | Teto absoluto por endereço, zero desativa. Entradas positivas. Agregação de carteiras por pessoa permanece off-chain. |
| Lastro | `lastro_apos_emissao`, `bloqueio_em_modo_restrito` → `unsat`. Retirar cobertura → emissão descoberta `sat` | `testFuzz_IssuanceRespectsCoverage`, `invariant_IssuanceAlwaysCovered`, `test_CoverageMath_512BitBoundaries` | `issueUsesLiveCoverage`, `redeemCounter`, `coverageParameterRange` | Usa reserva atestada efetiva, descontando resgates posteriores. A custódia real é externa. Validade e cobertura são reavaliadas a cada emissão. |
| Atomicidade | `acceptProposal*/atomicidade` → `unsat`. Falha em cada perna e mutações sem rollback com efeito parcial → `sat` | `testFuzz_RollbackAfterPaymentTokenFailure`, `test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack`, `test_Atomic_LyingTokenRejected`, `invariant_SettlementDeltasMatchModel` | `acceptIsAtomic` | Z3 assume commit transacional e pernas cooperativas quando entregues. Hardhat injeta revert na segunda ou terceira perna após pré-validação positiva. Tarifa zero omite a terceira perna. |
| Replay | `replay_sequencia`, `consumo_unico`, `replay`, `concorrente_bloqueada` → `unsat` | `testFuzz_SettledOfferNeverSettlesAgain`, `invariant_NoDoubleSettlement`, `test_RevertWhen_ReplayedAttestation` | `acceptIsAtomic`, `competingProposalCannotConsumeSameOffer`, `attestationMonotonic` | Consumo integral de oferta no MVP. Hashes de compromisso e assinatura de atestado são predicados no Z3. Ordens assinadas e fills parciais ficam fora do MVP. |
| Governança | `Omega/politica_valida`, `Omega/k_valido`, `versao_incrementa_modulo` → `unsat`. Mutações de papel → `sat` | `test_SeparatedRoles`, `test_RevertWhen_NonRoleChangesReserveGovernance`, `test_Events` | `policyGovernance`, `reserveGovernance`, `marketGovernance`, `credentialIssuance`, `revokePreservesSequence` | Papéis e signatário já resolvidos no modelo. Eventos e ECDSA têm testes dirigidos. |
| Tarifa | `Omega/taxa_nominal`, `maxFee`, `taxa_com_arredondamento` → `unsat`. Teto de 2% **efetivos** → contraexemplo `sat` | `test_Fee_RaisedAfterProposal_MaxFeeProtects`, `test_Fee_NominalLimitWithOneCentGross` | `nominalFeeCapped`, `acceptIsAtomic` | `feeBps ≤ 200` e `fee ≤ maxFee`. Em centavos, `fee × 10000 ≤ gross × 200 + 9999`. |
| Termos congelados | `captura_versoes_destinatario`, `termos_congelados`, `versoes_vigentes` → `unsat` | `test_FeeRecipientFrozenAtProposal`, `test_PolicyVersionChanged_BlocksPendingProposal` | `proposalCapturesTerms`, `committedTermsImmutable`, `acceptIsAtomic` | A versão é `uint32` modular. A tarifa vigente pode mudar antes do aceite e permanece sujeita ao `maxFee`. |
| Pré-validação (ADR 0001) | Guardas lógicas comuns em transferência, allowance no caminho delegado. `prevalidacao_com_papel_e_prazo` → `unsat`, com testemunhas de exclusão de papel e de overflow de prazo | Fuzz de `canTransfer`, `canTransferFrom` e `canIssue` | `transferChecks`, `delegatedChecks`, `issueUsesLiveCoverage` | Equivalência por aceitação, com o mesmo estado, papel de emissão e prazo representável. A ordem dos motivos de erro não faz parte da prova. |
| Privacidade | Esquema estrutural dos campos de credencial e ordem | Inspeção dos tipos, da API de registro e dos eventos | Inspeção estrutural do registro | Campos públicos como endereço e grupo são correlacionáveis. Ausência semântica de dados civis e tratamento off-chain ficam fora das provas. |

## Z3 e pytest

```powershell
verification\.venv\Scripts\python verification/z3/propriedades.py
verification\.venv\Scripts\python -m pytest verification/z3 --basetemp verification/.pytest-tmp
```

Saída real, com trechos da [transcrição integral do solver](../verification/z3/resultado.txt).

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

O CVL está especificado e aguardando a primeira execução. A compilação local do adaptador Solidity do scene de mercado com solc 0.8.28 produziu `Compiler run successful.` A checagem dos specs CVL continua pendente. [Instruções do Certora](../verification/certora/README.md).
