# Tarefa de implementação para o Codex: correções da revisão T2 (infraestrutura pública)

Você é o IMPLEMENTADOR desta rodada. Corrija, no branch `feat/p0-public-infra` (worktree atual),
todos os achados de `docs/reviews/review-t2.md` (sua própria revisão do commit `a841d60`).
O Claude vai revisar, rodar de novo e fazer o commit depois.

## Regras

- Não rode `git commit`, `git push`, `git checkout` de outro branch, `git stash` nem `git merge`.
- Não acesse Vercel, Railway, Alchemy, Etherscan nem outro serviço externo. Sem rede, sem
  publicação, sem transação. Não instale pacotes novos (pode usar `npm ci` com o lockfile).
- Nunca grave chaves, tokens ou URLs com chave. Valores de teste são gerados na hora.
- Não altere `contracts/src`.
- Pastas temporárias ficam em `%TEMP%\codex-fix-t2` (pytest com `--basetemp`).

## O que fazer

1. **Bloqueio:** reescreva o roteiro da Railway (`docs/integracao-servicos.md`, `apps/api/README.md`
   se houver, `docs/reports/t2-infra-publica.md`) para que o controle de deploys por push seja
   estabelecido ANTES de conectar a fonte; nenhum push pode publicar sem autorização explícita.
   Se `apps/api/railway.json` puder expressar isso, faça também.
2. **Corrigir antes da entrega (4):** amplie os formatos de credencial em
   `scripts/check-web-bundle.mjs` (com casos no `--self-test`), restrinja as exceções do
   scanner ao mínimo comprovado, valide os endereços on-chain da web contra o deployment da T1
   (formato, rede e não-zero; sem inventar endereços), e reforce as checagens de corpo em
   `scripts/smoke-api.mjs`.
3. **Observações (3):** trate as que forem baratas (distinção deploy novo/redeploy na Vercel,
   filtro do contexto Docker na Railway, origens CORS malformadas com teste em
   `apps/api/tests/test_server.py`); registre as que deixar de fora com o motivo.
4. Atualize `docs/reports/t2-infra-publica.md` e o que mais ficar desatualizado.

## Verificação (rode e cole a saída real)

- `apps/web`: `npm run typecheck`, `npm test`, `npm run build` (NEXT_TELEMETRY_DISABLED=1).
- `node scripts/check-web-bundle.mjs --self-test` e `node scripts/check-web-bundle.mjs`.
- `apps/api`: `python -m pytest --basetemp %TEMP%\codex-fix-t2\pytest -p no:cacheprovider`.
- API local + `node scripts/smoke-api.mjs http://127.0.0.1:<porta>`; smoke com a API desligada
  deve sair com 1.
- `node scripts/check-secrets.mjs`.

O Python da `.venv` aponta para o Python da Microsoft Store, que o sandbox pode não executar;
se acontecer, use outro Python local com os pacotes da `.venv` e registre.

## Entrega

Grave `docs/reports/fix-t2.md`: tabela achado → arquivo(s) alterado(s) → como foi resolvido →
teste que cobre; comandos e saídas reais; o que ficou pendente e por quê. Repita o resumo na
mensagem final.
