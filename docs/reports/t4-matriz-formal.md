# T4: matriz de evidências formais

Rodada de 2026-11-28 sobre a seção 7 do plano (verificação formal e segurança), com as correções da revisão de `17b3c2f`. O branch `feat/p1-formal-matrix` parte de `4ef65d1`, que contém os fontes de produção usados na verificação. [Matriz](../../verification/matriz-evidencias.md) · [Estrutura indutiva](../../verification/z3/estrutura-indutiva.md) · [Ordem do Prover](../../verification/certora/ordem-prover.md) · [Correções T4](fix-t4.md)

## Resumo

- **Matriz.** 17 propriedades, cada uma com modelo Z3, regra CVL, teste Solidity, código, rótulo por ferramenta, versão, comando, resultado e hipóteses.
- **Rótulos.** Z3: 16 `provada-modelo-z3` e 1 `especificada` (papéis distintos), mais dois `contraexemplo` secundários (cobertura global e teto absoluto). CVL: 17 `compila-local`. Certora Prover: 17 `não executada`. Solidity: 13 `testada-fuzz` e 4 `especificada` como rótulos principais. Zero `timeout` nas consultas locais.
- **Modelo Z3.** `propriedades.py` executa 930 consultas e `controles.py` executa 112. Elas incluem gerações, resgate, rotação com a fotografia selecionada e habilitação de cancelamentos sob pausa. `vivacidade/*` reagrupa guardas e verifica suficiência em um estado de Ω e satisfazibilidade. Seis testes estruturais conferem enumerações, pareamento, nomes e guardas de relógio.
- **Mutantes.** A classificação da suíte Solidity exige falha individual explícita em teste verde no original e inventário completo. O Z3 detecta 7/8 variantes. `motivo-trocado` muda o motivo de rejeição, fora da abstração. O Prover permanece `não executada` para as 8 variantes.
- **Transições da seção 7.** Há 12 passos da cota, 16 da moeda e 13 do mercado, com base e tentativa de aceite tratadas separadamente. A composição acrescenta 16 consultas de custódia e ordens para movimentações e passos de contexto. Os efeitos da administração dos tokens seguem as obrigações isoladas e o enquadramento documentado.

## Execuções

| Id | Comando | Saída |
|---|---|---|
| E1 | `cd verification/z3; & $python propriedades.py` | `930 consultas: {'sat': 330, 'unsat': 600} \| divergências: 0` |
| E2 | `cd verification/z3; & $python controles.py` | `112 consultas: {'sat': 37, 'unsat': 75} \| divergências: 0` |
| E3 | `cd verification/z3; & $python -m pytest -p no:cacheprovider --basetemp ..\.pytest-tmp .` | `1048 passed` (930 + 112 + 6) |
| E4 | `cd contracts; npx.cmd hardhat test solidity` | `194 passing`, 12 fuzz com `runs: 1000` e 18 invariantes com `runs: 64` |
| E5 | `cd contracts; npx.cmd hardhat test solidity --test-profile deep` | `194 passing`, 12 fuzz com `runs: 10000` e 18 invariantes com `runs: 256` |
| E6 | `node verification/mutantes-solidity.mjs --work <tmp>` | Original `194 passing`, `Mutantes mortos pela suíte Solidity: 8/8`. [Saída da campanha](../../verification/resultado-mutantes-solidity.txt) |
| E7 | `powershell.exe -NoProfile -File verification/certora/check-local.ps1 -PythonHome <pasta-do-Python>` | `Certora local: 14/14 configurations passed.` (`--compilation_steps_only`) |
| — | `node --test verification/mutantes-solidity.test.mjs` | `ℹ tests 4`, `ℹ pass 4`, `ℹ fail 0` |
| — | `node scripts/check-secrets.mjs` | Veja a saída no [relatório das correções](fix-t4.md). |

Z3 5.4.1, Python local 3.12.14 com pacotes da venv, pytest 9.2.0, Node 24.18.0, Hardhat 3.23.0, solc 0.8.28, Certora CLI 8.20.3, OpenJDK 21.0.13.1 e OpenZeppelin 5.6.1.

## O que mudou

| Arquivo | Conteúdo |
|---|---|
| `verification/matriz-evidencias.md` | Matriz, contagem de rótulos, tabela de mortes de mutantes, testemunhas, hipóteses H1–H10, divergências D1–D13 e lacunas L1–L6. |
| `verification/z3/modelo.py`, `propriedades.py`, `controles.py`, `test_controles.py` | Rotação, gerações, resgate, habilitação condicionada, eventos ambientais e testes estruturais. |
| `verification/z3/estrutura-indutiva.md` | Base e passo por invariante, guardas dependentes do relógio e eventos ambientais. |
| `verification/z3/resultado.txt` | Transcrição regravada: a versão de `4ef65d1` tinha 812 consultas, anterior à FIX-1. |
| `verification/z3/resultado-controles.txt` | Transcrição de E2. |
| `verification/mutantes-solidity.mjs`, `verification/mutantes-solidity.test.mjs`, `verification/resultado-mutantes-solidity.txt` | Campanha, regressões do parser e saída. |
| `contracts/test/{Fix1,Market,Policies,Reserve}.t.sol` | Cinco fuzz para exclusão, cancelamento sob pausa, tarifa, resgate e limites de atestação. |
| `verification/certora/ordem-prover.md`, `verification/certora/run-cloud.ps1` | Ordem, cobrança zero e aprovação escrita por configuração e commit. |
| `docs/verificacao-formal.md` | Aponta para a matriz e registra a contagem atual. |
| `docs/codex-tasks/review-t4.md` | Pedido de revisão independente, somente leitura. |

## Lacunas

1. Prover nunca executado: nenhuma regra CVL tem `verificada-prover`, e nenhuma morte de mutante em CVL foi observada.
2. Administração de papéis (`grantRole`, `revokeRole`, `renounceRole`) fora do Z3 e do fuzz.
3. Enum `Reason` e sua ordem, prévia do mercado como operação separada e histórico dos oráculos não selecionados fora do Z3.
4. Rotação e revogação de atestação cobertas por casos dirigidos e especificações CVL. Papéis distintos, congelamento de termos e débito efetivo de allowance também têm evidência dirigida.
5. Criptografia (ECDSA, EIP-712, Keccak) como predicados; efeitos externos (reentrância, `balanceOf` falso) como fronteira.
6. Privacidade apenas estrutural.

## Escopo das conclusões

`provada-modelo-z3` vale para o modelo abstrato com as hipóteses H1–H10. `testada-fuzz` vale para as amostras executadas. `compila-local` não é prova. Nenhuma afirmação desta rodada se apoia em resultado do Prover.
