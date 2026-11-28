# T4: matriz de evidências formais

Rodada de 2026-11-28 sobre a seção 7 do plano (verificação formal e segurança). Branch `feat/p1-formal-matrix`, criado de `origin/main` em `4ef65d1`. Nada foi enviado à Certora, nenhum serviço pago foi usado e `contracts/src` não mudou. [Matriz](../../verification/matriz-evidencias.md) · [Estrutura indutiva](../../verification/z3/estrutura-indutiva.md) · [Ordem do Prover](../../verification/certora/ordem-prover.md) · [Revisão pedida ao Codex](../codex-tasks/review-t4.md)

## Resumo

- **Matriz.** 17 propriedades, cada uma com modelo Z3, regra CVL, teste Solidity, código, rótulo por ferramenta, versão, comando, resultado e hipóteses.
- **Rótulos.** Z3: 17 `provada-modelo-z3` (com `contraexemplo` secundário, de propósito, em cobertura global e teto absoluto). CVL: 17 `compila-local`. Certora Prover: 17 `não executada`, 0 `verificada-prover`. Solidity: 12 `testada-fuzz`, 5 `especificada` (só testes unitários). 0 `timeout`.
- **Modelo Z3.** As 918 consultas existentes continuam verdes. `controles.py` acrescenta 106 consultas: pares de mutantes, vivacidade sob precondições explícitas, eventos ambientais, composição do mercado com passos de token e de ambiente, e a invariante nova `validade_credencial_limitada` com base e passos. `test_controles.py` acrescenta 6 testes estruturais (indução completa, nomes únicos, guardas dependentes do relógio).
- **Mutantes.** Suíte Solidity mata 8/8 (100%). Modelo Z3 mata 7/8 (87,5%); `motivo-trocado` só altera o motivo de rejeição, que o modelo não representa. CVL: 0/8 observados, porque a morte exige o Prover. Em 3 mutantes (`sem-debito-allowance`, `sem-teto`, `sem-validade-maxima`) só testes unitários detectam a alteração; nenhuma campanha fuzz ou invariante a detecta.
- **Transições da seção 7.** Emissão, transferência, transferência delegada, resgate, atualização de política, pausa, revogação, atestação, rotação de oráculo e liquidação já estavam no modelo. Esta rodada fechou a indução do mercado sob passos de token e de ambiente, antes ausente.

## Execuções

| Id | Comando | Saída |
|---|---|---|
| E1 | `cd verification/z3; ..\.venv\Scripts\python.exe propriedades.py` | `918 consultas: {'sat': 328, 'unsat': 590} \| divergências: 0` |
| E2 | `cd verification/z3; ..\.venv\Scripts\python.exe controles.py` | `106 consultas: {'sat': 33, 'unsat': 73} \| divergências: 0` |
| E3 | `cd verification/z3; ..\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp <tmp> .` | `1030 passed` (918 + 106 + 6) |
| E4 | `cd contracts; npx hardhat test solidity` | `189 passing` (Node 24.18.0, Hardhat 3.23.0, solc 0.8.28) |
| E5 | `cd contracts; npx hardhat test solidity --test-profile deep` | `189 passing`; 7 fuzz com `runs: 10000`; invariantes `runs: 256` |
| E6 | `node verification/mutantes-solidity.mjs --work <tmp>` | original `189 passing`; `Mutantes mortos pela suíte Solidity: 8/8` |
| E7 | `powershell.exe -NoProfile -File verification/certora/check-local.ps1` | `Certora local: 14/14 configurations passed.` (somente `--compilation_steps_only`) |
| — | `node scripts/check-secrets.mjs` | `Varredura local: ... 0 linhas suspeitas.`, saída 0 |

Versões: Z3 5.4.1, Python 3.12.10, pytest 9.2.0, Certora CLI 8.20.3, OpenJDK 21.0.13, OpenZeppelin 5.6.1.

## O que mudou

| Arquivo | Conteúdo |
|---|---|
| `verification/matriz-evidencias.md` | Matriz, contagem de rótulos, tabela de mortes de mutantes, testemunhas de não vacuidade, transições, hipóteses H1–H10, divergências D1–D11 e lacunas L1–L7. |
| `verification/z3/controles.py`, `verification/z3/test_controles.py` | Consultas novas e testes estruturais. |
| `verification/z3/estrutura-indutiva.md` | Base e passo por invariante, guardas dependentes do relógio e eventos ambientais. |
| `verification/z3/resultado.txt` | Transcrição regravada: a versão de `4ef65d1` tinha 812 consultas, anterior à FIX-1. |
| `verification/z3/resultado-controles.txt` | Transcrição de E2. |
| `verification/mutantes-solidity.mjs`, `verification/resultado-mutantes-solidity.txt` | Campanha de mutantes na suíte Solidity e sua saída. |
| `verification/certora/ordem-prover.md` | Ordem de submissão e checklist de cobrança, sem execução. |
| `docs/verificacao-formal.md` | Aponta para a matriz e registra a contagem atual. |
| `docs/codex-tasks/review-t4.md` | Pedido de revisão independente, somente leitura. |

## Achados

- **Transcrição Z3 desatualizada.** `verification/z3/resultado.txt` em `main` registrava 812 consultas; o script produz 918. Regravada.
- **Fuzz que não detecta mutantes.** `invariant_Concentration` e `invariant_NoGuardBypass` não detectam `sem-teto` no perfil padrão (amostragem: nenhuma entrada passou do teto); nenhum fuzz cobre a validade máxima de credencial.
- **Fuzz de allowance fraco.** O mutante `sem-debito-allowance` passa em `testFuzz_CanTransferFromMatchesExecution` e no handler de invariantes; só dois testes unitários o detectam. Sugestão: conferir `allowance` antes e depois no fuzz de `transferFrom` (fora do escopo desta rodada, que não altera `contracts/`).
- **Motivos fora do Z3.** O mutante `motivo-trocado` não é detectável no modelo, que só representa aceitação.
- **Âncoras de linha.** Referências `#Lnn` em `verification/z3/correspondencia.md` são anteriores à FIX-1.
- **Ambiente.** A primeira execução Hardhat falhou com `ENOSPC` (disco C: com cerca de 320 MB livres); depois houve espaço. Uma compilação de mutante falhou com `std::bad_alloc` do solc por falta de memória; o script passou a repetir erros de infraestrutura e a campanha final foi refeita do início.

## Lacunas

1. Prover nunca executado: nenhuma regra CVL tem `verificada-prover`, e nenhuma morte de mutante em CVL foi observada.
2. Administração de papéis (`grantRole`, `revokeRole`, `renounceRole`) fora do Z3 e do fuzz.
3. Enum `Reason` e sua ordem fora do Z3; rotação para oráculo com fotografia vigente só no CVL.
4. Fuzz sem `setPolicy`, `setReserveOracle`, `revokeAttestation`, `setFeeBps`, `setFeeRecipient`, `setAssetListed` e papéis.
5. Criptografia (ECDSA, EIP-712, Keccak) como predicados; efeitos externos (reentrância, `balanceOf` falso) como fronteira.
6. Privacidade apenas estrutural.
7. Âncoras de linha da correspondência a atualizar.

## Escopo das conclusões

`provada-modelo-z3` vale para o modelo abstrato com as hipóteses H1–H10. `testada-fuzz` vale para as amostras executadas. `compila-local` não é prova. Nenhuma afirmação desta rodada se apoia em resultado do Prover.
