# Revisão independente para o Codex: T2, infraestrutura pública (Vercel e Railway)

Você é o REVISOR desta rodada. A tarefa é somente leitura: avalie a branch `feat/p0-public-infra` contra `origin/main` e registre as conclusões. O objetivo é confirmar que a web e a API podem ser publicadas sem expor segredos e que os casos de falha estão cobertos. Nenhuma publicação foi feita.

Leia antes: `docs/reports/t2-infra-publica.md`, `docs/integracao-servicos.md` (seção "Segredos e configuração" e fase 5), `.env.example`, `apps/web/README.md`, `apps/web/vercel.json`, `apps/web/src/config.ts`, `apps/web/src/app/docs/[...arquivo]/route.ts`, `apps/api/Dockerfile`, `apps/api/Dockerfile.dockerignore`, `apps/api/railway.json`, `apps/api/server.py`, `apps/api/tests/test_server.py`, `scripts/check-web-bundle.mjs`, `scripts/smoke-api.mjs` e `scripts/check-secrets.mjs`.

## Regras

- Não altere arquivos rastreados, não rode `git commit`, `git push`, `git checkout` de outra branch nem `git merge`.
- Não acesse Vercel, Railway, Alchemy, Etherscan nem outro serviço externo. Não crie projetos, variáveis ou publicações. Não envie transações.
- Não coloque chaves, tokens ou URLs com chave em arquivos, comandos ou no relatório. Valores de teste devem ser gerados na hora e descartados.
- Pode rodar comandos locais: `npm ci`, `npm run typecheck`, `npm test` e `npm run build` em `apps/web` (com `NEXT_TELEMETRY_DISABLED=1`); `python -m pytest --basetemp <pasta-temporaria>` em `apps/api`; `node scripts/check-secrets.mjs`; `node scripts/check-web-bundle.mjs --self-test`; `node scripts/check-web-bundle.mjs`; e a API local (`python -m uvicorn server:app` em `apps/api` com `PYTHONPATH` apontando para `economics`) seguida de `node scripts/smoke-api.mjs http://127.0.0.1:<porta>`. Se Docker estiver disponível, `docker build -f apps/api/Dockerfile .` a partir da raiz também é permitido.

## Pontos a verificar

1. **Variáveis públicas.** Toda variável lida por `apps/web/src` com `process.env` está documentada em `apps/web/README.md` e `.env.example`, e nenhuma delas carrega valor secreto. Confira se algum código de servidor ou de build lê variável sem o prefixo `NEXT_PUBLIC_` e a injeta na saída estática.
2. **Modo demonstração e on-chain.** Confirme em `config.ts` e nos testes que todos os endereços vazios levam ao modo demonstração e que endereço inválido, zero ou de outra rede não vira leitura silenciosa. A descrição no README e no relatório deve corresponder ao código.
3. **Build na Vercel com Root Directory `apps/web`.** Avalie se a build depende de algo fora de `apps/web` além de `docs/` (rota `/docs/...`). Confirme o comportamento descrito quando `docs/` não está disponível: a build deve falhar, sem publicar páginas vazias. Avalie se `vercel.json` (`npm ci`, `git.deploymentEnabled: false`) é suficiente e coerente com o passo a passo.
4. **Varredura da build.** Avalie os casos de falha de `check-web-bundle.mjs`: padrões ausentes (provedores de RPC, formatos de chave), o critério de procedência para hex de 64 caracteres (valor aceito quando aparece em `src/` ou nas dependências criptográficas instaladas), as exceções para valores gerados pelo Next (chaves de preview e `routeCache.key`) e os diretórios ignorados (`cache/`, `dev/`). Indique se algum caminho permitiria que um segredo de configuração passasse sem achado. Rode o autoteste e a varredura numa build real; se puder, rode também uma build com uma variável de servidor fictícia e `--canary=<mesmo valor>`.
5. **Imagem da API.** O Dockerfile copia somente o necessário (`Dockerfile.dockerignore`), roda sem root, escuta em `0.0.0.0:$PORT` e o healthcheck usa `/health`. Verifique se as dependências de `requirements.txt` bastam para o caminho de importação de `server:app` (o motor econômico também tem módulos que importam numpy e scipy, fora desse caminho). Avalie a configuração descrita para a Railway: contexto na raiz, `/apps/api/railway.json` como arquivo de configuração e o comportamento se o `Dockerfile.dockerignore` não for aplicado pelo builder.
6. **CORS.** A decisão registrada é manter `CORS_ORIGINS` vazia (CORS desligado) enquanto a web não chama a API, com lista explícita e sem curinga se isso mudar. Confira `server.py` e `tests/test_server.py`: origens parecidas, `null`, curinga, caminho, credenciais e espaços.
7. **Smoke da API.** `smoke-api.mjs` deve falhar (saída 1) quando a API está fora do ar ou responde fora do contrato, e cobrir pelo menos uma entrada inválida com 4xx e corpo `detail.codigo`/`detail.mensagem`.
8. **Relatório.** Os comandos e saídas citados em `docs/reports/t2-infra-publica.md` são reproduzíveis, os custos estão descritos como estimativas a confirmar no painel e as pendências (autorização de publicação, endereços Sepolia da T1) estão claras.

## Entrega

Grave `docs/reviews/review-t2.md` (arquivo não rastreado, sem commit) com:

- commit revisado e comandos executados, com as saídas reais;
- achados numerados, cada um com arquivo e linha, severidade (bloqueia publicação / corrigir antes da entrega / observação), cenário concreto e correção sugerida;
- o que não pôde ser verificado e por quê.

Mensagem final: número de achados por severidade e se a branch está pronta para a publicação manual autorizada.
