# Tarefa de implementação para o Codex: correções da revisão T3 (Digital Twin v2)

Você é o IMPLEMENTADOR desta rodada. Corrija, no branch `feat/p1-twin-pareto` (worktree atual),
todos os achados de `docs/reviews/review-t3-codex.md` (sua própria revisão do commit `7827c28`).
O Claude vai revisar, rodar de novo e fazer o commit depois. Dados 100% sintéticos.

## Regras

- Não rode `git commit`, `git push`, `git checkout` de outro branch, `git stash` nem `git merge`.
- Sem rede, sem serviços pagos, sem instalar pacotes. Não altere `contracts/src`.
- Pastas temporárias em `%TEMP%\codex-fix-t3`. Mantenha `OPENBLAS_NUM_THREADS=1`.

## O que fazer, em ordem

1. **Viabilidade (problema):** valide quantidade, preço e bruto de ponta a ponta em
   `tarifa_contrato.cotar` e no simulador com os limites do Solidity (`uint128` para cada
   valor, não só para o bruto). Corrija o caminho que liquida acima do limite de bruto e o
   filtro global de spreads que descarta negócios válidos. Transforme os dois contraexemplos
   da revisão em testes de regressão.
2. **Equivalência da tarifa (problema):** `cotar` deve rejeitar quantidade ou preço acima de
   `uint128` como o contrato. Acrescente os casos de fronteira em `CASOS_SOLIDITY` ou testes.
3. **Bootstrap (ressalva):** trate o caso em que todas as réplicas são descartadas (erro
   explícito ou IC marcado como indisponível, nunca exceção silenciosa) com teste.
4. **Epsilon-restrição (ressalva):** defina e implemente a regra de tolerância quando a margem
   de A for negativa; documente em `research/twin-v2-pareto.md`.
5. **Saída web (problema):** preserve a precisão dos parâmetros em `web-summary.json` (2,5% não
   pode virar 3%) com teste.
6. **Regenere** `twin/out/v2/` com
   `python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2` (~6 min) e
   confirme que `twin/out/default/` (R09) continua idêntico byte a byte.
7. **Textos (problema + ressalva):** atualize `research/twin-v2-pareto.md` e
   `docs/reports/t3-twin-pareto.md` com os números novos: IC de V3 em D cruzando zero,
   aumentos locais de Q, o que os bloqueios contam, e as limitações (regra de admissão,
   pontuação aproximada do matching, ajuste contábil da canibalização, viabilidade média vs. por
   trajetória). Todo número citado vem dos CSVs novos.

## Verificação (rode e cole a saída real, a partir de `economics/`)

- `python -m pytest --basetemp %TEMP%\codex-fix-t3\pytest -p no:cacheprovider`
- R09: `python -m glina_econ.twin --config twin/config_default.json --out %TEMP%\codex-fix-t3\v1`
  e comparação byte a byte com `twin/out/default/`.
- v2 regenerado e uma segunda execução em `%TEMP%\codex-fix-t3\v2` idêntica a `twin/out/v2/`.

O Python da `.venv` aponta para o Python da Microsoft Store, que o sandbox pode não executar;
se acontecer, use outro Python local com os pacotes da `.venv` e registre.

## Entrega

Grave `docs/reports/fix-t3.md`: tabela achado → arquivo(s) → solução → teste; números que
mudaram (antes → depois); comandos e saídas reais; pendências. Repita o resumo na mensagem final.
