# Tarefa de revisão independente para o Codex: T4, matriz de evidências formais

Você é o REVISOR INDEPENDENTE da rodada T4. A rodada foi feita pelo Claude no branch `feat/p1-formal-matrix`. Sua tarefa é **somente leitura**: conferir se cada afirmação da matriz tem evidência reproduzível e registrar divergências. Não corrija nada.

## Regras

- Somente leitura. Sem commit, sem push, sem PR, sem edição de arquivos versionados. Arquivos temporários só fora do repositório ou em pastas ignoradas (`verification/.pytest-tmp/`, `.certora_internal/`).
- Não envie nada à Certora: não rode `run-cloud.ps1` e não use `CERTORAKEY`. Não use serviços pagos nem rede além do necessário para `git fetch`.
- Não altere `contracts/src`.
- Use exatamente os rótulos da matriz: `especificada`, `compila-local`, `verificada-prover`, `contraexemplo`, `timeout`, `não executada`, `provada-modelo-z3`, `testada-fuzz`.
- Um `unsat` no modelo Z3 não prova o Solidity. Compilação CVL não é prova.

## Preparação

```powershell
git fetch origin
git worktree add <pasta-revisao> origin/feat/p1-formal-matrix
```

As ferramentas locais (venv Python com `z3-solver` e `certora-cli`, JDK 21, solc 0.8.28, `node_modules` de `contracts/`) podem ser ligadas por junção a partir de outra cópia do repositório, como descrito em `verification/certora/README.md`. Registre de onde vieram.

## Leitura

1. `verification/matriz-evidencias.md` (alvo principal).
2. `verification/z3/estrutura-indutiva.md`, `verification/z3/controles.py`, `verification/z3/test_controles.py`.
3. `verification/mutantes-solidity.mjs` e `verification/certora/mutantes/*/`.
4. `verification/certora/ordem-prover.md`, `verification/certora/run-cloud.ps1`, `verification/certora/check-local.ps1`.
5. `docs/reports/t4-matriz-formal.md` e a alteração em `docs/verificacao-formal.md`.
6. Para conferir correspondência: `verification/z3/modelo.py`, `verification/z3/propriedades.py`, `verification/z3/correspondencia.md`, `contracts/src/*.sol`, `contracts/test/*.t.sol`, `verification/certora/*.spec`.

## Reprodução

Rode e cole a saída real (início, fim e contagens) de cada comando:

```powershell
cd verification/z3
..\.venv\Scripts\python.exe propriedades.py
..\.venv\Scripts\python.exe controles.py
..\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp ..\.pytest-tmp .
cd ..\..\contracts
npx hardhat test solidity
npx hardhat test solidity --test-profile deep
cd ..
node verification/mutantes-solidity.mjs --work <pasta-temporária-fora-do-repo>
powershell.exe -NoProfile -File verification/certora/check-local.ps1
node scripts/check-secrets.mjs
```

Se uma ferramenta não estiver disponível, diga qual e marque as linhas afetadas como não reproduzidas, sem estimar o resultado.

## Perguntas a responder

1. **Contagens.** As contagens da seção "Execuções" (918/328/590, 106/33/73, 1030 passed, 189 passing, kill rate) batem com a sua execução?
2. **Rótulos.** Em cada uma das 17 linhas, o rótulo de cada ferramenta é sustentado pelas consultas e testes citados? Aponte qualquer `provada-modelo-z3` sem consulta `unsat` correspondente, qualquer `testada-fuzz` sem teste fuzz ou invariante que de fato exercite a propriedade, e qualquer rótulo mais forte que a evidência.
3. **Indução.** A estrutura base + passo está completa para as invariantes declaradas? Alguma transição do modelo ficou sem passo? A composição do mercado com passos de token e de ambiente (`indutiva/mercado/*`) cobre o que a matriz diz?
4. **Controles negativos.** Cada par `original/...` (`unsat`) e `mutante/...` (`sat`) em `controles.py` reproduz fielmente a alteração da variante correspondente em `verification/certora/mutantes/`? A obrigação que falha no mutante é a mesma que a matriz diz proteger? O script Solidity restaura os fontes e mede a morte corretamente (testes que passam no original e falham no mutante)?
5. **Vivacidade.** As precondições explícitas em `vivacidade/*` são formuladas de modo independente das guardas, ou repetem as guardas literalmente? Diga o que essas consultas mostram e o que não mostram.
6. **Relógio e eventos.** A classificação de guardas dependentes do relógio e a tabela de eventos ambientais estão corretas em relação ao `modelo.py` e ao Solidity?
7. **Hipóteses e divergências.** H1–H10 e D1–D11 estão completas? Há divergência entre modelo e Solidity não listada? As âncoras de linha citadas na matriz batem com `contracts/src` em `4ef65d1`?
8. **Prover.** A ordem e o checklist de `ordem-prover.md` impedem uma submissão sem confirmação de cobrança e sem aprovação explícita? Algum passo do roteiro depende de algo que o `run-cloud.ps1` não faz?

## Saída

Escreva o resultado em `docs/reviews/review-t4-codex.md` **na sua pasta de revisão, sem commit**, e repita o resumo na mensagem final:

- tabela `achado | severidade (alta, média, baixa, observação) | arquivo:linha | evidência (comando e saída) | sugestão`;
- lista de afirmações confirmadas por reprodução;
- lista de afirmações não reproduzidas e o motivo.

Use linguagem neutra e descritiva. Separe o que você executou do que apenas leu.
