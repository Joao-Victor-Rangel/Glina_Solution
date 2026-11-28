# Registro de revisoes (Claude implementa, Codex revisa)

Cada rodada: quem implementou, quem revisou, o que foi apontado, o que mudou, evidencia.

## Rodada R01-1 — 28/11/2026

- Implementacao: Claude (commit `R01` em `feat/r01-guards`).
- Revisao adversarial: Codex CLI 0.172.0, `codex exec -s read-only` (sem permissao de escrita). Prompt: `docs/reviews/prompt-r01.md`. Parecer integral: `docs/reviews/codex-r01.md`.
- Codex nao executou testes; os achados foram deduzidos do codigo, com contraexemplos.

| # | Severidade | Achado do Codex | Decisao | Mudanca | Teste |
|---|---|---|---|---|---|
| 1 | media | `issue(x, 0)` prorrogava a carencia de todo o saldo | aceito | emissao zero rejeitada (`ZERO_ISSUE` / `ZeroIssue`) | `test_RevertWhen_ZeroIssue_LockUnchanged` |
| 2 | media | `canTransfer` dava OK com `from = 0` e ignorava allowance do operador | aceito | `INVALID_ADDRESS`; novo `canTransferFrom(spender, ...)` com `INSUFFICIENT_ALLOWANCE` | `test_InvalidAddressReason`, `test_CanTransferFrom_AllowanceExactAndInfinite`, `testFuzz_CanTransferFromMatchesExecution` |
| 3 | baixa | `canIssue` dava OK antes de overflow ou revertia com `Panic` | aceito | checagem de folga do supply (`SUPPLY_LIMIT`) e comparacao do teto sem soma | `test_SupplyLimit_NoPanic`, `test_CapComparison_ExactAndAbove` |
| 4 | baixa | invariantes usavam o proprio contrato como oraculo e aceitavam "tudo reverte" | aceito | modelo fantasma independente de travas e supply; divergencia contada nos dois sentidos; pausa no handler | `invariant_LockMatchesModel`, `invariant_SupplyMatchesNetIssuance`, `invariant_NoWrongRejection` |
| 5 | baixa | cobertura de `transferFrom`, teto reduzido, permissoes e eventos menor que o anunciado | aceito | testes dirigidos novos | `test_TransferFrom_LockupCapPauseExpiryAllowance`, `test_LoweringCap_BlocksEntryOnly`, `test_RevertWhen_NonRoleCallsAdminFunctions`, `test_SeparatedRoles`, `test_Events` |

Decisoes discutiveis levantadas pelo Codex:
- Valor zero barrado pelo teto: **aceito**, teto so se aplica quando algo entra (alinha com o ADR 0001).
- `Redeemed` sem operador: **aceito**, evento agora inclui `operator`.
- Resgate administrativo durante pausa e sem consentimento: **mantido** (saida controlada de carteira revogada); risco documentado no ADR. Separacao de papeis no deploy fica para R07/R02.
- Trava unica com maior prazo em emissoes sucessivas: **mantido** (conservador, documentado); lotes por emissao ficam como extensao.
- Teto por endereco, nao por pessoa: **mantido**; hipotese operacional de uma carteira por investidor (SPEC 3.3).

Resultado apos correcoes: `npx hardhat test solidity` → 41 passing (unitarios, 2 fuzz com 1000 execucoes cada, 6 invariantes com 64 sequencias de profundidade 50). Hardhat 3.23.0, solc 0.8.28, OpenZeppelin 5.6.1.
