# T2: infraestrutura pública (Vercel e Railway)

Branch `feat/p0-public-infra`, a partir de `origin/main` em `4ef65d1`, data 2026-11-28. Nada foi publicado: nenhum projeto Vercel ou serviço Railway foi criado, nenhuma variável foi configurada nos painéis e nenhuma transação foi enviada. Este relatório deixa a web (`apps/web`) e a API (`apps/api`) prontas para a publicação manual, que depende de autorização.

## O que mudou e por quê

| Arquivo | Mudança | Motivo |
|---|---|---|
| `apps/web/vercel.json` | Novo. Preset `nextjs`, `npm ci`, `npm run build` e `git.deploymentEnabled: false`. | Build reproduzível pelo lockfile e nenhuma publicação automática por push, como pede `docs/integracao-servicos.md`. |
| `apps/web/README.md` | Tabela dos modos demonstração e on-chain, aviso sobre `NEXT_PUBLIC_*` e seção "Publicação na Vercel". | A lista de variáveis já existia; faltavam os modos, a configuração do projeto e a dependência de `docs/`. |
| `.env.example` | Bloco da web atualizado (`NEXT_PUBLIC_EXPLORER_URL`, `USD`, `GBP`), `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` marcadas como reservadas e `CORS_ORIGINS` vazia por padrão. | O arquivo ainda dizia "interface em outra branch" e não listava três variáveis lidas por `apps/web/src/config.ts`. |
| `docs/integracao-servicos.md` | Linhas da Vercel e da Railway e fase 5 atualizadas. | Refletir a configuração versionada e a decisão de CORS. |
| `scripts/check-web-bundle.mjs` | Novo. Varre `apps/web/.next` após a build. | Garantir que nenhuma chave, token ou RPC com chave chegue ao navegador. |
| `scripts/smoke-api.mjs` | Novo. Smoke test somente de leitura para uma URL base. | Validar a API local e, depois de autorizado, a publicada. |
| `apps/api/tests/test_server.py` | Novo. 13 testes do CORS de `server.py`. | O CORS por lista já existia, mas não tinha testes. |
| `docs/codex-tasks/review-t2.md` | Novo. Pedido de revisão independente para o Codex. | Revisão somente leitura desta branch. |

O que já existia e foi mantido: `apps/api/Dockerfile` (contexto na raiz, Python 3.12.10 slim, usuário sem root, `0.0.0.0:$PORT`, healthcheck em `/health`), `apps/api/Dockerfile.dockerignore`, `apps/api/railway.json` e o CORS por lista em `apps/api/server.py`. Não houve mudança em `apps/web/src`, `apps/api/glina_api`, contratos ou motor econômico.

### Build da web fora da Raiz

O Turbopack usa `apps/web` como raiz, pois é a única pasta com lockfile, e a compilação não importa nada de fora dela. A única dependência externa é a rota `src/app/docs/[...arquivo]/route.ts`, que lê `docs/reports/gas.md`, `docs/review-log.md` e `docs/privacidade-onchain.md` com `readFile` durante a pré-renderização (`force-static`) e grava o resultado como arquivo estático. Em produção não há leitura de disco.

Teste com `docs/` renomeada temporariamente: a build falha e não publica páginas vazias.

```text
Error occurred prerendering page "/docs/reports/gas.md". Read more: https://nextjs.org/docs/messages/prerender-error
Error: ENOENT: no such file or directory, open '<repo>\docs\reports\gas.md'
Export encountered an error on /docs/[...arquivo]/route: /docs/reports/gas.md, exiting the build.
```

Portanto a Vercel precisa da opção **Include files outside the root directory in the Build Step** ativada (é o padrão ao importar com Root Directory) e a publicação deve vir da integração Git ou da CLI executada na raiz do repositório. Enviar só a pasta `apps/web` falha de forma visível. Não alterei a rota, que está fora do escopo desta tarefa.

### Variáveis da web

Todas são públicas e copiadas para o JavaScript na build. Alterar uma variável exige nova build.

| Variável | Modo demonstração | Modo on-chain |
|---|---|---|
| `NEXT_PUBLIC_CHAIN_ID` | vazio (padrão 11155111) | `11155111` |
| `NEXT_PUBLIC_EXPLORER_URL` | vazio | vazio (usa `https://sepolia.etherscan.io`) ou outro explorador HTTPS |
| `NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS` | vazio | endereço do IdentityRegistry |
| `NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS` | vazio | endereço do RestrictedShare |
| `NEXT_PUBLIC_EUR_ADDRESS`, `NEXT_PUBLIC_USD_ADDRESS`, `NEXT_PUBLIC_GBP_ADDRESS` | vazio | um TokenizedCurrency por moeda |
| `NEXT_PUBLIC_BRL_ADDRESS` | vazio | TokenizedCurrency de pagamento (BRL de teste) |
| `NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS` | vazio | ReserveOracle |
| `NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS` | vazio | SecondaryMarket |
| `NEXT_TELEMETRY_DISABLED` | `1` | `1` |

O modo demonstração vale quando todos os oito endereços estão vazios (`isDemo` em `config.ts`). Com qualquer endereço preenchido, a web lê a rede pela carteira injetada; endereço inválido ou zero é descartado e sinalizado na tela, e rede diferente da configurada gera aviso. `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` não são lidas pela build atual.

### Decisão de CORS

Mantive o mecanismo existente (`CORS_ORIGINS` em `server.py`) em vez de criar `API_ALLOWED_ORIGINS`, para não ter duas variáveis com o mesmo papel. A recomendação para a Railway é deixar `CORS_ORIGINS` **vazia**, o que desliga o CORS: a web atual não chama a API (usa `src/data/explicacoes.json` exportado), então nenhuma origem de navegador precisa de acesso. A API continua acessível por `curl`, pelo smoke test e pela documentação OpenAPI em `/docs`, pois CORS só limita navegadores. Se um cliente de navegador passar a usar a API, basta preencher a lista com as origens exatas, por exemplo o domínio de produção da Vercel. O código já recusa curinga, caminho, consulta, fragmento e credenciais na URL, impedindo a inicialização, e não envia `Access-Control-Allow-Credentials`. Os novos testes cobrem esses casos e também origens parecidas e `null`.

## Comandos e saídas

Ambiente: Windows 11, Node 24.18.0, Python 3.12.10 (venv `apps/api/.venv` ligado por junção). **Docker não está instalado nesta máquina**, então a imagem não foi construída. Em seu lugar, montei em uma pasta temporária exatamente os arquivos que o Dockerfile copia (`apps/api/{requirements.txt,server.py,glina_api/*.py}`, `economics/glina_econ/{*.py,twin/*.py}`, `contracts/src/*.sol`). Rodei o Uvicorn a partir de `app/apps/api` com `PYTHONPATH=app/economics`, como no Dockerfile, e com `numpy` e `scipy` bloqueados na importação, pois não estão em `requirements.txt`. As 16 versões fixadas em `requirements.txt` são as mesmas do venv usado.

### API (layout da imagem, porta 8017, `CORS_ORIGINS=http://localhost:3100`)

```powershell
node scripts/smoke-api.mjs http://127.0.0.1:8017 --cors-allowed=http://localhost:3100 --cors-denied=https://exemplo.invalid
```

```text
Smoke da API em http://127.0.0.1:8017
ok    GET /health (HTTP 200, 136 ms)
ok    POST /explain (motivo por nome) (HTTP 200, 73 ms)
ok    POST /explain (retorno de revert) (HTTP 200, 19 ms)
ok    POST /quote (exemplo 6.1) (HTTP 200, 19 ms)
ok    POST /quote (entrada explicita) (HTTP 200, 11 ms)
ok    GET /policies/catalogo (HTTP 200, 12 ms)
ok    POST /explain {} -> 422 (HTTP 422, 63 ms, 422 ENTRADA_INVALIDA)
ok    POST /explain motivo desconhecido -> 422 (HTTP 422, 13 ms, 422 MOTIVO_DESCONHECIDO)
ok    POST /quote Q negativo -> 422 (HTTP 422, 13 ms, 422 ENTRADA_INVALIDA)
ok    POST /quote JSON malformado -> 422 (HTTP 422, 12 ms, 422 ENTRADA_INVALIDA)
ok    GET /rota-inexistente -> 404 (HTTP 404, 13 ms, 404 ROTA_DESCONHECIDA)
ok    GET /explain -> 405 (HTTP 405, 15 ms, 405 METODO_INVALIDO)
ok    CORS permitido para http://localhost:3100 (HTTP 200, 14 ms, allow-origin ecoado)
ok    CORS negado para https://exemplo.invalid (HTTP 200, 14 ms, preflight 400, sem allow-origin)
14/14 verificacoes passaram.
```

O comando do `HEALTHCHECK` do Dockerfile, executado com `PORT=8017`, terminou com saída 0. Com a API desligada, o smoke termina com saída 1 (`0/12 verificacoes passaram`, `fetch failed (ECONNREFUSED)`); com URL inválida (`ftp://x`), termina com saída 2. Após o smoke, o processo do Uvicorn ocupava cerca de 50 MB de memória residente no Windows.

```powershell
cd apps/api; .venv\Scripts\python -m pytest -q -p no:cacheprovider --basetemp <pasta-temporaria>
```

```text
74 passed, 1 warning in 3.27s
```

Antes eram 61 testes; os 13 novos estão em `tests/test_server.py`. O aviso é o mesmo de antes, uma depreciação do `TestClient` do Starlette.

### Web (`apps/web`, `npm ci` real, `NEXT_TELEMETRY_DISABLED=1`)

```text
npm ci            -> added 125 packages in 2m
npm run typecheck -> tsc --noEmit, sem erros
npm test          -> Test Files 4 passed (4); Tests 47 passed (47)
npm run build     -> Next.js 16.4.6 (Turbopack), Compiled successfully, 13/13 static pages
```

```text
Route (app)
┌ ○ /
├ ○ /_not-found
├ ○ /auditoria
├ ○ /carteira
├ ○ /compliance
├ ○ /digital-twin
├   /docs/[...arquivo]
│ ├ ● /docs/reports/gas.md
│ ├ ● /docs/review-log.md
│ └ ● /docs/privacidade-onchain.md
├ ○ /explicacoes
├ ○ /lastro
└ ○ /mercado
```

Todas as rotas são estáticas, então a Vercel não executa funções para servir o site.

### Varredura da build

```powershell
node scripts/check-web-bundle.mjs --self-test
node scripts/check-web-bundle.mjs
```

```text
Autoteste: 9 achados plantados detectados, 0 falsos positivos nos controles.
Varredura da build: 363 arquivos de texto (82 publicos), 10.8 MiB, 0 canarios, 0 achados.
Hex de 64 caracteres aceitos por procedencia: 47 valores distintos encontrados em 7465 arquivos de src/ e dependencias criptograficas; 4 chaves de preview e 13 hashes routeCache gerados pelo Next ignorados.
```

O script procura chaves OpenAI, Anthropic, GitHub, AWS, Google, Stripe e Slack, tokens Vercel e Railway em atribuição, chaves PEM, URLs de banco com senha, RPCs com chave (Alchemy, Infura, QuickNode, Ankr, Chainstack, Blast e Tenderly), URLs com `apikey`, `key` ou `token` na consulta, atribuições do tipo `*_PRIVATE_KEY` e hex de 64 caracteres.

Na primeira varredura, a build trazia cerca de 400 hex de 64 caracteres: constantes das curvas e do hash-to-curve de `@noble/curves`, tópicos de eventos e valores gerados pelo próprio Next. Uma lista fixa de exceções seria frágil, então o critério é a procedência: o valor só é aceito se também aparece em `apps/web/src` (versionado e já coberto pelo `check-secrets.mjs`) ou nas dependências criptográficas instaladas (`@noble`, `@scure`, `viem`, `ox`, `abitype`). Um segredo vindo de configuração não está nesses lugares. Duas exceções pontuais são aceitas pela estrutura exata do JSON, e ambas ficam em arquivos só de servidor: as chaves de preview que o Next gera em cada build e o `routeCache.key` dos arquivos `.meta`. `cache/` e `dev/` não entram no deploy e são ignorados. Os valores encontrados são impressos abreviados.

Teste de vazamento com uma build "canário". Defini `SEPOLIA_PRIVATE_KEY`, `OPENAI_API_KEY`, `SEPOLIA_RPC_URL` (formato Alchemy), `ETHERSCAN_API_KEY` e `DATABASE_URL` com valores aleatórios descartáveis e `NEXT_PUBLIC_EXPLORER_URL` com uma URL canário, rodei `npm run build` e varri a saída:

```text
GLINA_BUNDLE_CANARIES=<5 valores de servidor> node scripts/check-web-bundle.mjs
Varredura da build: 363 arquivos de texto (82 publicos), 10.8 MiB, 5 canarios, 0 achados.   (saída 0)

node scripts/check-web-bundle.mjs --canary=<url do explorador>
static/chunks/3w22mqdgwt1ki.js [publico]: canario de variavel de servidor: https://ca...mple (40 car.)
Varredura da build: ... 1 canarios, 2 achados.   (saída 1, controle positivo)
```

Depois desse teste, o rótulo do achado passou a ser `valor canario encontrado`, pois o canário também serve para variáveis públicas.

Nenhuma variável de servidor entrou na build. A variável pública foi detectada no chunk do navegador, o que mostra que a varredura enxerga valores injetados. Depois do teste, a build final foi refeita sem essas variáveis.

### Segredos no repositório

```text
node scripts/check-secrets.mjs -> Varredura local: 249 arquivos de texto, 0 linhas suspeitas.
```

## Passo a passo para a publicação (quando autorizada)

Pré-requisito: esta branch integrada em `main` pelo supervisor, pois `apps/web/vercel.json` só vale no branch que a Vercel constrói. Antes de cada publicação, rode localmente `npm ci`, `npm run build` e `node scripts/check-web-bundle.mjs` com as mesmas variáveis públicas que serão usadas no painel.

### Railway (API)

1. Em railway.com, entre com o GitHub e confirme que o plano é o Trial com o crédito de US$ 5. Na instalação do app da Railway no GitHub, dê acesso somente ao repositório `Glina_Solution`.
2. **New Project → Empty Project**, depois **+ Create → Empty Service**. Comece vazio para configurar tudo antes do primeiro build; a opção "Deploy from GitHub repo" inicia um build imediatamente.
3. No serviço, abra **Settings**:
   - **Source → Root Directory:** deixe vazio, ou seja, a raiz do repositório. O Dockerfile copia `economics/` e `contracts/src`.
   - **Config-as-code → Railway Config File:** `/apps/api/railway.json`. Ele define builder `DOCKERFILE`, `dockerfilePath: apps/api/Dockerfile`, `healthcheckPath: /health` e `healthcheckTimeout: 60`.
   - **Networking:** não defina porta; a Railway injeta `PORT` e o Uvicorn usa esse valor. Depois do primeiro deploy, use **Generate Domain** para obter `https://<servico>.up.railway.app`.
   - **Deploy:** uma réplica. Se o painel oferecer "Serverless" (suspender sem tráfego), ative-o para economizar crédito.
4. Em **Variables**, defina `RAILWAY_DOCKERFILE_PATH=apps/api/Dockerfile` (redundância caso o arquivo de configuração não seja lido) e `CORS_ORIGINS` vazia. Não defina `DATABASE_URL` nem `OPENAI_*`.
5. **Com autorização**, conecte o repositório em **Settings → Source → Connect Repo**, branch `main`. Isso dispara o primeiro build. Em seguida, procure em **Source** a opção de desligar o deploy automático por push. Se ela não existir no plano, use um branch dedicado (por exemplo `deploy/api`), atualizado só quando houver nova autorização.
6. Valide: `node scripts/smoke-api.mjs https://<servico>.up.railway.app --cors-denied=https://exemplo.invalid`. Os logs de build devem mostrar o Dockerfile `apps/api/Dockerfile`.

### Vercel (web)

1. Em vercel.com, entre com o GitHub no plano Hobby e dê ao app da Vercel acesso somente a `Glina_Solution`.
2. **Add New… → Project → Import** `Joao-Victor-Rangel/Glina_Solution`.
3. Na tela **Configure Project**:
   - **Root Directory:** **Edit** e escolha `apps/web`. Mantenha marcada a opção de incluir arquivos fora da Root Directory na build.
   - **Framework Preset:** Next.js. Build e install vêm de `vercel.json` (`npm run build`, `npm ci`); não sobrescreva.
   - **Environment Variables:** `NEXT_TELEMETRY_DISABLED=1`. No modo demonstração, nada mais. No modo on-chain, as variáveis da tabela acima, nos ambientes Production e Preview.
4. O botão **Deploy** dessa tela cria a primeira publicação de produção. **Só clique com autorização.**
5. Depois, em **Settings → Build and Deployment**, defina **Node.js Version 24.x** (a mesma da CI) e confirme que o Root Directory ficou `apps/web`. Com `git.deploymentEnabled: false`, pushes não publicam. Novas publicações são manuais: em **Deployments → ⋯ → Redeploy**, ou pela CLI na raiz do repositório com o projeto vinculado.
6. Valide: abra `/`, `/explicacoes`, `/docs/review-log.md` e confira o aviso "Demonstração (dados fictícios)" no modo demonstração. No modo on-chain, troque para Sepolia na MetaMask e confira a tela Auditoria.
7. Para mudar de modo: altere as variáveis e faça **Redeploy**, pois as variáveis entram na build.

## Custos

- **Railway:** o serviço consome o crédito único de US$ 5 do Trial por memória, CPU e tráfego enquanto estiver ativo. A API é pequena (cerca de 50 MB residentes medidos localmente, CPU quase nula em repouso). Pela ordem de grandeza dos preços de uso, o custo deve ficar em poucos dólares por mês, mas confirme os valores e as condições do Trial no painel antes de autorizar. Confira também no painel o que acontece quando o crédito acaba e se há limite de gasto configurável. Para limitar o gasto: uma réplica, suspensão sem tráfego quando disponível, nenhum banco e remoção do serviço depois da avaliação.
- **Vercel Hobby:** gratuito, restrito a uso pessoal e não comercial. O site é todo estático (sem funções), então o consumo se limita a builds e tráfego. Confira no painel os limites mensais do Hobby.

## Riscos

1. **Imagem Docker não construída localmente.** Sem Docker, o `pip install` sobre `python:3.12.10-slim` e o `USER 10001` não foram exercitados. O layout de arquivos, as importações sem numpy e scipy, as versões fixadas e o healthcheck foram verificados fora do contêiner. O primeiro build na Railway, ou um `docker build -f apps/api/Dockerfile .` em outra máquina, fecha essa lacuna.
2. **`Dockerfile.dockerignore` no builder da Railway.** O arquivo segue a convenção do BuildKit, não verificada no builder da Railway. Se for ignorado, o contexto enviado é o repositório inteiro. A imagem não muda, pois os `COPY` são explícitos e `.env` não está no Git, mas o upload fica maior.
3. **API pública sem autenticação nem limite de taxa.** As entradas têm tamanho limitado (24 dígitos, campos fixos) e o cálculo é leve, mas tráfego abusivo consome o crédito. A mitigação é operacional: acompanhar o uso, suspender o serviço ou removê-lo depois da avaliação.
4. **Variáveis públicas usadas por engano.** Uma chave colocada em `NEXT_PUBLIC_*` ficaria exposta. A varredura detecta os formatos comuns, mas só se for executada; ela ainda não faz parte da CI.
5. **Primeiro clique em Deploy.** A importação na Vercel e a conexão do repositório na Railway publicam imediatamente, independentemente de `git.deploymentEnabled`. Por isso esses passos estão marcados como dependentes de autorização.
6. **Termos do Hobby.** O uso deve continuar não comercial; uma versão comercial exige plano pago.
7. **Ajustes na Railway.** O deploy automático e a suspensão sem tráfego dependem do plano. Os nomes das opções no painel podem mudar; o passo a passo descreve a intenção de cada ajuste.

## Pendências

- Publicação real na Railway e na Vercel: depende de autorização explícita do usuário e da integração desta branch em `main`.
- Modo on-chain: depende dos endereços Sepolia da tarefa T1. Até lá, a publicação recomendada é o modo demonstração.
- Build da imagem com Docker, local ou na Railway, e smoke contra a URL publicada.
- Opcional: um passo na CI que rode `node scripts/check-web-bundle.mjs` depois do `npm run build`. Este passo não foi adicionado porque `.github/` está fora do escopo desta tarefa.
- Revisão independente do Codex com `docs/codex-tasks/review-t2.md`.
