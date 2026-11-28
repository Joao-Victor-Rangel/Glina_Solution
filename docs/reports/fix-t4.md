# Correções da revisão T4

Revisão de `17b3c2f` no worktree `feat/p1-formal-matrix`. Os fontes de produção são os de `4ef65d1`. A verificação usou a toolchain local e os pacotes já instalados. O Prover permanece `não executada`. [Revisão A1–A13](../reviews/review-t4-codex.md) · [Matriz](../../verification/matriz-evidencias.md)

## Achados e verificação

Os IDs remetem aos comandos e às saídas abaixo. `unsat` indica refutação da negação de uma obrigação sobre o modelo Z3. `sat` indica uma testemunha para a fórmula consultada.

| Achado | Arquivo(s) | Solução | Evidência |
|---|---|---|---|
| A1 · Papéis | `verification/matriz-evidencias.md` | Linha 7 reclassificada como `especificada` em Z3. As 25 remoções de guarda incidem sobre o booleano de autorização. IDs e hierarquia aparecem nas especificações CVL, e a separação tem unitário Solidity. | E1, `sem/emissor: sat`; E4/E5, `test_SeparatedRoles()`; E7, `14/14 configurations passed`. |
| A2 · Prévias | `verification/matriz-evidencias.md`, `docs/verificacao-formal.md` | Linha 3 restringe a evidência Z3 às ações de token. D2 documenta papel e prazo da emissão. D13 registra `orderAllowed` para a equivalência do aceite à prévia das pernas. | E1, `prevalidacao_com_papel_e_prazo: unsat` e exceções `sat`; E2, oito implicações `unsat` e oito precondições `sat`; E4/E5, testes diferenciais de transferências, emissão lastreada e pernas. |
| A3 · Allowances na exclusão e na reemissão | `verification/z3/{modelo,propriedades}.py`, `contracts/test/Fix1.t.sol`, `verification/matriz-evidencias.md` | O modelo preserva o registro inteiro em revogação ou exclusão repetida. Consultas distinguem a primeira exclusão, reemissão do operador para outros titulares e renovação ativa. D12 registra o escopo. | E1, 24 obrigações `unsat` e duas testemunhas de primeira exclusão `sat`; E4/E5, `testFuzz_FirstExclusionInvalidatesOperatorAllowance` e unitários. |
| A4 · Oráculo de destino | `verification/z3/{modelo,controles}.py`, `verification/matriz-evidencias.md`, `verification/z3/correspondencia.md` | A seleção usa a fotografia do destino e admite selecionar o mesmo oráculo. A falta de fotografia vigente bloqueia emissão. D11 registra a projeção da fotografia e cita o unitário que rejeita `setReserveOracle` para um EOA. A transição entre fotografias também é escrita em CVL. | E2, bloqueio condicionado e preservação da fotografia no mesmo oráculo `unsat`; emissão possível com substituta `sat`; E4/E5, `test_RevertWhen_NonRoleChangesReserveGovernance()`. |
| A5 · Composição | `verification/z3/{estrutura-indutiva.md,test_controles.py}`, `docs/reports/t4-matriz-formal.md` | Documentadas 16 consultas explícitas e as preservações por enquadramento. O teste estrutural exige as obrigações de mercado, custódia e tentativa por slot, além da enumeração das 16 consultas. | E2, 16 `indutiva/mercado/*` com `unsat`; E3, `1048 passed`, incluindo a checagem estrutural. |
| A6 · Runner | `verification/mutantes-solidity.mjs`, `verification/mutantes-solidity.test.mjs`, `verification/resultado-mutantes-solidity.txt` | Classificação exige falha individual explícita, contagens coerentes, status de processo e inventário completo. Registra abortos como erro de campanha. Cada campanha tem uma subpasta exclusiva e a restauração protege inclusive uma escrita parcial. O runner chama o CLI instalado diretamente com Node. | E6, `Mutantes mortos pela suíte Solidity: 8/8`, 47 falhas individuais; E8, `ℹ tests 4`, `ℹ pass 4`, `ℹ fail 0`. |
| A7 · Pré-condições do Prover | `verification/certora/{run-cloud.ps1,ordem-prover.md,README.md}` | O wrapper exige registro de cobrança zero e aprovação escrita por configuração e commit, com os fontes de submissão correspondentes ao commit. A confirmação de conta, cota e autenticidade das referências é humana. | E9, nove recusas, uma aceitação das guardas isoladas e zero erros de sintaxe. |
| A8 · Vivacidade | `verification/z3/{controles.py,estrutura-indutiva.md}`, `verification/matriz-evidencias.md` | As precondições reaproveitam as guardas. A análise cobre suficiência para habilitação em um estado de Ω e satisfazibilidade. Progresso temporal e validação semântica independente das guardas ficam fora desse resultado. | E2, oito `precondicoes_explicitas_habilitam: unsat`, oito `precondicoes_satisfaziveis: sat` e cinco testemunhas sob pausa. |
| A9 · Escopo de fuzz | `contracts/test/{Fix1,Market,Policies,Reserve}.t.sol`, `verification/matriz-evidencias.md` | Cinco fuzz exercitam exclusão, teto nominal e `maxFee`, cancelamentos sob pausa, papel/saldo/trava no resgate da cota e rejeição de salto, validade máxima e marca futura em atestação. As células delimitam o escopo e citam unitários para as demais rejeições. | E4/E5, cinco novos fuzz verdes com `runs: 1000` e `runs: 10000`, respectivamente. |
| A10 · Relógio | `verification/z3/{controles.py,test_controles.py,estrutura-indutiva.md}` | `cancelOffer` consulta validade da oferta. `cancelProposal` consulta oferta e proposta. A revogação da atestação lê o relógio no efeito sobre a validade e preserva a sequência. | E2, `trunca_validade_em_now: unsat`; E3, enumeração das guardas de relógio. |
| A11 · Déficit e eventos | `verification/z3/{controles.py,estrutura-indutiva.md}`, `verification/matriz-evidencias.md` | A testemunha de déficit exige fotografia vigente e insuficiência numérica. A transição a oráculo sem fotografia usa supply positivo. A tabela ambiental identifica pós-condições `unsat` e testemunhas `sat` em colunas próprias. | E2, `deficit/transferencia_e_resgate_habilitados: sat` e `saudavel_antes_sem_fotografia_depois: sat`. |
| A12 · Contagem de passos | `verification/matriz-evidencias.md`, `verification/z3/estrutura-indutiva.md`, `docs/reports/t4-matriz-formal.md` | Contagem de 12 passos da cota, 16 da moeda e 13 do mercado, com base e tentativa fora dos 13. Para `taxa_nominal`, são 14 consultas ao incluir a base. | E1, 13 passos de mercado mais o construtor com `habilitada`; duas consultas `tentativa/Omega/atomica_em_Omega: unsat`. E3, estrutura do mercado. |
| A13 · Tarifa zero e referências | `verification/matriz-evidencias.md`, `verification/z3/correspondencia.md`, `docs/verificacao-formal.md` | Linha 5 especifica duas pernas com tarifa zero e três com tarifa positiva. As âncoras apontam aos fontes de `4ef65d1`. A afirmação de igualdade em Certora cobre os specs, cenas, configurações e fontes de variantes preexistentes. | E1, `duas_pernas_taxa_zero: sat`; E4/E5, `test_Fee_ZeroSkipsFeeLeg()`; `git diff --exit-code 4ef65d1 -- contracts/src`, saída 0. |

## Contagens antes → depois

| Medida | `17b3c2f` | Worktree revisado |
|---|---:|---:|
| Linhas da matriz | 17 | 17 |
| Z3 `provada-modelo-z3` / `especificada` | 17 / 0 | 16 / 1 |
| Z3 `contraexemplo` secundário | 2 | 2 |
| Solidity `testada-fuzz` / `especificada` (rótulo principal) | 12 / 5 | 13 / 4 |
| CVL `compila-local` / Prover `não executada` | 17 / 17 | 17 / 17 |
| Propriedades Z3 (`sat` / `unsat`) | 918 (328 / 590) | 930 (330 / 600) |
| Controles Z3 (`sat` / `unsat`) | 106 (33 / 73) | 112 (37 / 75) |
| Pytest | 1.030 | 1.048 |
| Hardhat por perfil (total / fuzz / invariantes) | 189 / 7 / 18 | 194 / 12 / 18 |
| Mutantes detectados, Z3 / Solidity | 7/8 / 8/8 | 7/8 / 8/8 |
| Configurações CVL compiladas | 14/14 | 14/14 |

## Execuções locais

Os logs de trabalho ficaram em `%TEMP%\codex-fix-t4`. `verification\.venv\Scripts\python.exe --version` retornou `No Python at ...PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\python.exe`. Para E1–E3 foi usado o Python local 3.12.14 com `PYTHONPATH` apontado para `verification/.venv/Lib/site-packages`. Para E4–E6 foram usados Node 24.18.0 e Hardhat 3.23.0, com cópia do cache local do compilador em `%TEMP%\codex-fix-t4\localapp`, npm offline e telemetria desativada.

### E1–E3 · Z3 e pytest

Comandos a partir de `verification/z3`.

```powershell
$python = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
$env:PYTHONPATH = (Resolve-Path ../.venv/Lib/site-packages).Path
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
& $python propriedades.py
& $python controles.py
& $python -m pytest -p no:cacheprovider --basetemp ../.pytest-tmp .
```

Trechos das saídas, com código 0 nos três comandos. [E1 integral](../../verification/z3/resultado.txt) · [E2 integral](../../verification/z3/resultado-controles.txt)

```text
Z3 5.4.1 | timeout=10000 ms/consulta | random_seed=0
cota/issue/sem/emissor: sat (esperado sat)
cota/issue/prevalidacao_com_papel_e_prazo: unsat (esperado unsat)
cota/issue/prevalidacao_sem_papel: sat (esperado sat)
cota/issue/prevalidacao_fronteira_uint64: sat (esperado sat) | now=18446744073709551614, lockup=2
cota/credentialIssue/operador_nao_reativa_allowances_da_quarentena: unsat (esperado unsat)
cota/credentialIssue/renovacao_ativa_preserva_allowances: unsat (esperado unsat)
cota/permanentlyExclude/primeira_exclusao_invalida_allowances: unsat (esperado unsat)
cota/permanentlyExclude/primeira_exclusao_com_allowance_positiva: sat (esperado sat)
moeda/redeem/exige_resgatador_e_saldo: unsat (esperado unsat)
moeda/redeem/trava_limitada_ao_saldo_restante: unsat (esperado unsat)
mercado/acceptProposal0/tentativa/Omega/atomica_em_Omega: unsat (esperado unsat)
mercado/acceptProposal0/duas_pernas_taxa_zero: sat (esperado sat)
930 consultas: {'sat': 330, 'unsat': 600} | divergências: 0
```

```text
vivacidade/cota/transfer/precondicoes_explicitas_habilitam: unsat (esperado unsat)
vivacidade/cota/transfer/precondicoes_satisfaziveis: sat (esperado sat)
evento/moeda/setReserveOracle/sem_fotografia_vigente_bloqueia_emissao: unsat (esperado unsat)
evento/moeda/setReserveOracle/mesmo_oraculo_preserva_fotografia: unsat (esperado unsat)
evento/moeda/setReserveOracle/saudavel_antes_sem_fotografia_depois: sat (esperado sat)
evento/moeda/setReserveOracle/fotografia_substituta_permite_emissao: sat (esperado sat)
evento/moeda/revokeAttestation/trunca_validade_em_now: unsat (esperado unsat)
evento/moeda/deficit/transferencia_e_resgate_habilitados: sat (esperado sat) | supply=4, reservaEfetiva=0, k=10000
vivacidade/mercado/cancelOffer/sob_pausa: sat (esperado sat)
vivacidade/mercado/cancelProposal0/sob_pausa: sat (esperado sat)
vivacidade/mercado/cancelProposal1/sob_pausa: sat (esperado sat)
112 consultas: {'sat': 37, 'unsat': 75} | divergências: 0
```

```text
platform win32 -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0
collected 1048 items
============================ 1048 passed in 22.90s ============================
```

### E4–E5 · Hardhat

Comandos a partir de `contracts`.

```powershell
npx.cmd hardhat test solidity
npx.cmd hardhat test solidity --test-profile deep
```

Trechos da saída padrão, código 0.

```text
    ✔ testFuzz_RedeemWhilePausedRequiresRoleAndBalance(uint256,uint256) (runs: 1000)
    ✔ testFuzz_FirstExclusionInvalidatesOperatorAllowance(uint256,uint256) (runs: 1000)
    ✔ testFuzz_RevertWhen_AttestationBoundsExceeded(uint64,uint64,uint256) (runs: 1000)
    ✔ testFuzz_FeeLimits(uint16,uint128) (runs: 1000)
    ✔ testFuzz_CancelWorksWhilePaused(uint64) (runs: 1000)
  194 passing
```

Trechos da saída deep, código 0.

```text
    ✔ testFuzz_RedeemWhilePausedRequiresRoleAndBalance(uint256,uint256) (runs: 10000)
    ✔ testFuzz_FirstExclusionInvalidatesOperatorAllowance(uint256,uint256) (runs: 10000)
    ✔ testFuzz_RevertWhen_AttestationBoundsExceeded(uint64,uint64,uint256) (runs: 10000)
    ✔ testFuzz_FeeLimits(uint16,uint128) (runs: 10000)
    ✔ testFuzz_CancelWorksWhilePaused(uint64) (runs: 10000)
  194 passing
```

### E6 · Campanha Solidity

```powershell
$work = Join-Path $env:TEMP 'codex-fix-t4'
node verification/mutantes-solidity.mjs --work (Join-Path $work 'mut') --out (Join-Path $work 'mutantes.json')
```

Saída 0. Os testes de cada variante estão na [transcrição da campanha](../../verification/resultado-mutantes-solidity.txt). A conferência posterior encontrou `Restauração da cópia: 6 arquivos iguais por SHA-256.` e `Falhas individuais: 47.`.

```text
original: exit=0 194 passing (31.805s)
motivo-trocado: morto exit=1 190 passing, 4 failing
replay-oraculo: morto exit=1 192 passing, 2 failing
sem-carencia: morto exit=1 189 passing, 5 failing
sem-cobertura: morto exit=1 180 passing, 14 failing
sem-debito-allowance: morto exit=1 192 passing, 2 failing
sem-perna-tarifa: morto exit=1 180 passing, 14 failing
sem-teto: morto exit=1 189 passing, 5 failing
sem-validade-maxima: morto exit=1 193 passing, 1 failing
Mutantes mortos pela suíte Solidity: 8/8
```

### E7 · Certora local

`powershell.exe -NoProfile -File verification/certora/check-local.ps1` retornou `certoraRun --version failed. If its Python is missing, pass -PythonHome.`. A chamada usando o Python local retornou 0.

```powershell
$pythonHome = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
powershell.exe -NoProfile -File verification/certora/check-local.ps1 -PythonHome $pythonHome
```

```text
certora-cli 8.20.3
openjdk version "21.0.13.1" 2026-11-17 LTS
Version: 0.8.28+commit.7893614a.Windows.msvc
OpenZeppelin Contracts 5.6.1
PS> certoraRun ./verification/certora/currency.conf --packages @openzeppelin=verification/cache/certora-deps/@openzeppelin --compilation_steps_only
exit=0
PS> certoraRun ./verification/certora/mutantes/sem-validade-maxima/mutant.conf --packages @openzeppelin=verification/cache/certora-deps/@openzeppelin --compilation_steps_only
exit=0
Certora local: 14/14 configurations passed.
```

### E8 · Regressões do runner

`node --test verification/mutantes-solidity.test.mjs`, saída 0.

```text
ℹ tests 4
ℹ suites 0
ℹ pass 4
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
```

### E9 · Guardas de aprovação

O harness temporário usa `[System.Management.Automation.Language.Parser]::ParseFile(...)` sobre `verification/certora/run-cloud.ps1` e executa apenas as guardas extraídas pela AST, com registro fictício e respostas simuladas para `git`. A extração termina antes da leitura da chave e da carga da toolchain.

```powershell
powershell.exe -NoProfile -File (Join-Path $env:TEMP 'codex-fix-t4/verify-prover-gates.ps1')
```

```text
Sintaxe PowerShell: 0 erros
Recusa confirmada: sem -Confirm
Recusa confirmada: sem registro
Recusa confirmada: sem aprovacao escrita
Recusa confirmada: sem evidencia de cobranca zero
Recusa confirmada: cobranca possivel
Recusa confirmada: cobranca zero sem booleano
Recusa confirmada: configuracao divergente
Recusa confirmada: commit divergente
Recusa confirmada: fontes divergentes
Registro local aceito pelas guardas isoladas
```

### E10 · Varredura local

`node scripts/check-secrets.mjs`. A primeira chamada retornou 1 porque a revisão repetia a semente pública do perfil deep. A comparação local confirmou igualdade com a configuração. Substituí a repetição por um link para a semente exata. [Semente do perfil deep](../../contracts/hardhat.config.ts#L60)

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
"docs/reviews/review-t4-codex.md":109: hex de 64 caracteres
Varredura local: 258 arquivos de texto, 1 linhas suspeitas.
```

A segunda chamada retornou 0.

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
Varredura local: 258 arquivos de texto, 0 linhas suspeitas.
```

## Pendências

- Resultados por regra, `satisfy`, sanidade e mutantes CVL aguardam uma rodada autorizada no Prover. Esta rodada executou somente compilação e tipagem local. Plano, cota e aprovação da conta também ficaram fora desta rodada.
- A campanha de mutantes Solidity usou o perfil padrão. O deep foi executado sobre a suíte original.
- IDs e hierarquia de papéis, motivos de rejeição e o histórico de oráculos não selecionados ficam fora do modelo. As limitações de fuzz por propriedade estão na matriz.
