# Tarefa de implementação para o Codex: correções da revisão T4 (matriz de evidências formais)

Você é o IMPLEMENTADOR desta rodada. Corrija, no branch `feat/p1-formal-matrix` (worktree
atual), todos os 13 achados de `docs/reviews/review-t4-codex.md` (sua própria revisão do commit
`17b3c2f`). O Claude vai revisar, rodar de novo e fazer o commit depois. Use linguagem neutra e
descritiva de métodos formais.

## Regras

- Não rode `git commit`, `git push`, `git checkout` de outro branch, `git stash` nem `git merge`.
- Não envie nada à Certora: não rode `run-cloud.ps1`, não use `CERTORAKEY`. Sem rede, sem
  serviços pagos, sem instalar pacotes.
- Não altere `contracts/src`. Testes novos em `contracts/test` são permitidos.
- Pastas temporárias em `%TEMP%\codex-fix-t4` ou nas pastas ignoradas
  (`verification/.pytest-tmp/`, `.certora_internal/`).
- Rótulos permitidos, sem inventar outros: `especificada`, `compila-local`,
  `verificada-prover`, `contraexemplo`, `timeout`, `não executada`, `provada-modelo-z3`,
  `testada-fuzz`. Na dúvida, rebaixe o rótulo em vez de inflar a evidência.

## O que fazer

1. **Rótulos e escopo:** ajuste o enunciado ou o rótulo das linhas 3 e 7 e de cada
   `testada-fuzz` sem teste que exercite a propriedade (exclusão permanente, limites de tarifa,
   cancelamento sob pausa, resgate, entradas inválidas de atestação). Onde for barato, escreva o
   teste fuzz/invariante em vez de rebaixar.
2. **Modelo × Solidity:** registre em `verification/matriz-evidencias.md` e na lista D1–D11 (ou
   D12+) as divergências apontadas: allowances na exclusão inicial do operador, rotação de
   oráculo sem fotografia vigente, unitário correto para oráculo sem código. Corrija o modelo Z3
   quando a divergência for do modelo.
3. **Relógio, eventos e vivacidade:** corrija a classificação de `cancelOffer`, da revogação da
   atestação e da testemunha de déficit; reescreva o texto de `vivacidade/*` dizendo que as
   precondições reaproveitam as guardas e o que isso mostra e não mostra (ou formule-as de
   modo independente).
4. **Mutantes:** faça `verification/mutantes-solidity.mjs` tratar suíte abortada como erro da
   campanha, não como morte (só conta morte com teste que passa no original e falha no mutante),
   com teste do próprio script se possível.
5. **Prover:** deixe explícito em `ordem-prover.md` e em `run-cloud.ps1` (sem executá-lo contra a
   nuvem) que cobrança e aprovação escrita são pré-condições; o script deve recusar sem elas.
6. Atualize contagens e textos em `verification/matriz-evidencias.md`,
   `docs/reports/t4-matriz-formal.md` e `docs/verificacao-formal.md`.

## Verificação (rode e cole a saída real)

```powershell
cd verification/z3
..\.venv\Scripts\python.exe propriedades.py
..\.venv\Scripts\python.exe controles.py
..\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp ..\.pytest-tmp .
cd ..\..\contracts
npx hardhat test solidity
npx hardhat test solidity --test-profile deep
cd ..
node verification/mutantes-solidity.mjs --work <pasta-temporaria-fora-do-repo>
powershell.exe -NoProfile -File verification/certora/check-local.ps1
node scripts/check-secrets.mjs
```

O Python da `.venv` aponta para o Python da Microsoft Store, que o sandbox pode não executar;
se acontecer, use outro Python local com os pacotes da `.venv` e registre. Se o cache
compartilhado do compilador do Hardhat estiver bloqueado, use cópia temporária como na revisão.

## Entrega

Grave `docs/reports/fix-t4.md`: tabela achado → arquivo(s) → solução → evidência (comando e
saída); contagens antes → depois; pendências e motivo. Repita o resumo na mensagem final.
