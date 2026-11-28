# Rodada R10-1 — lastro, atestacoes e bloqueio de emissao (28/11/2026)

- Implementacao: Claude (commit `904e47f` em `feat/r10-reserve`).
- Revisao adversarial: Codex CLI 0.172.0, `codex exec -s read-only` (sem permissao de escrita). Prompt: `docs/reviews/prompt-r10.md`. Parecer integral: `docs/reviews/codex-r10.md`.
- Codex nao executou testes; os achados foram deduzidos do codigo, com contraexemplos.

## Desenho revisado
- `ReserveOracle`: atestacao EIP-712 (dominio `Glina ReserveOracle`/`1`, chainId, contrato verificador) com `token, reserve, redeemedMark, sequence, issuedAt, validUntil`; signatario precisa ter `ATTESTOR_ROLE` na submissao; qualquer conta retransmite. Rejeita sequencia repetida/menor, `issuedAt` futuro ou regressivo, atestacao ja vencida e validade > 7 dias. Deficit e aceito e registrado (`ReserveDeficit`; `ReserveRestored` quando volta a cobrir).
- `TokenizedCurrency`: toda emissao exige oraculo, atestacao valida no instante da execucao e `R_ef >= k (L + q)`, com k em pontos-base (10000 = 1,0) limitado a [1,0; 3,0]; comparacao exata via `R >= ceil(k X / 10000)` com produto em 512 bits. `R_ef` desconta resgates posteriores a fotografia (`redeemedMark`). Transferencias e resgates seguem em deficit.

## Achados

| # | Severidade | Achado do Codex | Decisao | Mudanca | Teste |
|---|---|---|---|---|---|
| 1 | media | Marca de resgates "do futuro" era aceita (reserva efetiva 0) e, quando o contador a alcancava, reativava a reserva inteira sem descontar o resgate; a subtracao modular ainda dava reserva 1 com marca 2 e R = 2^256-1 | aceito | `submit` rejeita `redeemedMark > totalRedeemed()` (`FutureRedeemedMark`); contador de resgates agora monotono com aritmetica checada (sem volta modular); `effectiveReserve` retorna 0 se a marca superar o contador (defesa em profundidade) | `test_RevertWhen_FutureRedeemedMark_EvenAfterCounterCatchesUp`, `test_RevertWhen_FutureMarkWithMaxReserve` |
| 2 | media | Atestacao com `sequence = type(uint64).max` travava a moeda no oraculo para sempre | aceito | salto maximo de sequencia `MAX_SEQUENCE_GAP = 1000` (`SequenceGapTooLarge`); lacunas pequenas continuam permitidas para atestacoes assinadas e nao publicadas | `test_RevertWhen_SequenceGapTooLarge` |
| 3 | baixa | `coverageOf` retornava k = 0 e supply = 0 antes da primeira atestacao, divergindo de `reserveStatus` | aceito | `coverageOf` preenche supply, k, exigido e reserva efetiva mesmo sem atestacao (`attested/valid/covered` falsos) | `test_NotConfigured_And_NoAttestation` (comparacao das duas visoes) e `invariant_OracleAndTokenAgree` |
| 4 | baixa | Testes nao cobriam fronteiras de 512 bits, mutacao campo a campo, fotografia retida durante resgates nem provavam que o handler atinge todos os desfechos | aceito | harness de `CoverageMath`; vetor `R = 2^256-1`, `k = 10001`, `cap = floor(R*10000/k)`; handler com `attestHeld` (marca lida antes do resgate e submetida depois) e contadores de rejeicao por deficit e por validade | `test_CoverageMath_512BitBoundaries`, `test_RevertWhen_AnySignedFieldMutated`, `test_HandlerReachesAllOutcomes`, invariantes com `attestHeld` |

## Decisoes discutiveis levantadas pelo Codex
- **Escopo da revogacao** (revogar o papel nao invalida assinaturas pendentes se a mesma chave voltar a ter o papel; `revokeAttestation` encerra so o registro vigente): **mantido**, com procedimento operacional: chave comprometida e revogada e nunca reconcedida; nova chave recebe `ATTESTOR_ROLE`; admin chama `revokeAttestation` para encerrar a validade vigente. Epoca de autorizacao fica como extensao.
- **Ordem observavel = ordem publicada** (fotografia retida ainda valida e de sequencia maior pode ser publicada antes de outra mais nova; mesmo `issuedAt` ordenado por sequencia): **mantido**. A janela e limitada por `MAX_VALIDITY` (7 dias) e pela sequencia estritamente crescente; uma atestacao mais nova publicada invalida todas as anteriores. Front-running de uma atestacao de deficit por uma emissao no mesmo bloco e inerente a qualquer oraculo on-chain.
- **Incidentes so em submissoes** (subir k ou resgatar nao emite `ReserveDeficit`/`ReserveRestored`): **mantido**; os eventos descrevem fotografias. O estado corrente vem de `reserveStatus()`/`coverageOf()`, e `MinCoverageUpdated` registra a mudanca de k. A emissao usa sempre a regra corrente, nunca o flag `deficit`.
- **Confianca concentrada no custodiante e no admin raiz** (admin do oraculo administra atestadores; admin do token troca o oraculo; oraculo incompativel faz a emissao reverter; voltar a um oraculo antigo reativa um registro ainda valido nele): **mantido e documentado**. Troca de oraculo exige `DEFAULT_ADMIN_ROLE` (nao o admin de politica) e codigo no endereco; falha de oraculo bloqueia emissao (falha segura); emissao ainda exige `ISSUER_ROLE`. A separacao de papeis no deploy fica para R07/R02.

## Resultado
`npx hardhat test solidity` apos as correcoes: **79 passing** (41 anteriores + 38 da R10: 32 unitarios, 1 fuzz com 1000 execucoes e 5 invariantes com 64 sequencias de profundidade 50). Hardhat 3.23.0, solc 0.8.28, OpenZeppelin 5.6.1.
