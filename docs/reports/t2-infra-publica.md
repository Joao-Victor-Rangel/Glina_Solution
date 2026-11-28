# T2: infraestrutura pública (Vercel e Railway)

Branch `feat/p0-public-infra`, a partir de `origin/main` em `4ef65d1`, data 2026-11-28. A publicação da web e da API depende de autorização. Esta versão incorpora as correções da revisão independente. [Implementação e verificação das correções](fix-t2.md)

## O que mudou e por quê

| Arquivo | Mudança | Motivo |
|---|---|---|
| `apps/web/vercel.json` | Novo. Preset `nextjs`, `npm ci`, `npm run build` e `git.deploymentEnabled: false`. | Build reproduzível pelo lockfile e nenhuma publicação automática por push, como pede `docs/integracao-servicos.md`. |
| `apps/web/README.md` | Tabela dos modos demonstração e on-chain, aviso sobre `NEXT_PUBLIC_*` e seção "Publicação na Vercel". | A lista de variáveis já existia; faltavam os modos, a configuração do projeto e a dependência de `docs/`. |
| `.env.example` | Bloco da web atualizado (`NEXT_PUBLIC_EXPLORER_URL`, `USD`, `GBP`), `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` marcadas como reservadas e `CORS_ORIGINS` vazia por padrão. | O arquivo ainda dizia "interface em outra branch" e não listava três variáveis lidas por `apps/web/src/config.ts`. |
| `docs/integracao-servicos.md` | Linhas da Vercel e da Railway e fase 5 atualizadas. | Refletir a configuração versionada e a decisão de CORS. |
| `scripts/check-web-bundle.mjs` e `scripts/web-bundle-public-hex.mjs` | Varrem `apps/web/.next` após a build. Canários são procurados nos bytes, e as exceções da heurística são restritas a valores públicos aprovados e campos gerados no servidor. | Complementar a revisão da configuração pública com a inspeção do artefato. |
| `apps/web/scripts/check-public-config.mjs` e `apps/web/src` | A build valida as variáveis efetivas do Next. A aplicação compara rede e endereços com o manifesto aprovado da T1. | Liberar os contratos apenas quando a configuração corresponder ao deployment esperado e a carteira estiver em Sepolia. |
| `scripts/smoke-api.mjs` | Smoke test de leitura com validação de status, campos, códigos de erro e CORS. | Validar a API local e, depois de autorizado, a publicada. |
| `apps/api/server.py` e `apps/api/tests/test_server.py` | O CORS exige a forma serializada pelo navegador, com testes de aceitação e rejeição. | Evitar uma lista que silenciosamente não corresponde ao cabeçalho Origin. |
| `.dockerignore` e `apps/api/Dockerfile` | O filtro de contexto fica na raiz e os `COPY` selecionam arquivos Python ou Solidity pelos tipos esperados. | Reduzir o contexto e impedir a cópia de outros tipos de arquivo para a imagem. |
| `docs/codex-tasks/review-t2.md` | Novo. Pedido de revisão independente para o Codex. | Revisão somente leitura desta branch. |

O Dockerfile usa Python 3.12.10 slim, usuário sem root, `0.0.0.0:$PORT` e healthcheck em `/health`. `apps/api/railway.json` configura builder e saúde. O controle do gatilho de publicação é estabelecido antes da conexão da fonte.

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
| `NEXT_PUBLIC_EXPLORER_URL` | vazio ou `https://sepolia.etherscan.io` | vazio ou `https://sepolia.etherscan.io`, com barra final opcional |
| `NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS` | vazio | endereço do IdentityRegistry |
| `NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS` | vazio | endereço do RestrictedShare |
| `NEXT_PUBLIC_EUR_ADDRESS`, `NEXT_PUBLIC_USD_ADDRESS`, `NEXT_PUBLIC_GBP_ADDRESS` | vazio | um TokenizedCurrency por moeda |
| `NEXT_PUBLIC_BRL_ADDRESS` | vazio | TokenizedCurrency de pagamento (BRL de teste) |
| `NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS` | vazio | ReserveOracle |
| `NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS` | vazio | SecondaryMarket |
| `NEXT_TELEMETRY_DISABLED` | `1` | `1` |

O modo demonstração vale quando todos os oito endereços estão vazios. O modo on-chain exige endereços com 20 bytes, diferentes de zero e iguais aos contratos correspondentes em `apps/web/src/data/deployment-t1.json` na chain ID `11155111`. A carteira precisa reportar essa rede antes de liberar os clientes. A configuração pode ser parcial quando a T1 publicar somente parte dos contratos. O manifesto permanece vazio até a conferência do deployment autorizado. A build recusa variáveis `NEXT_PUBLIC_*` fora do conjunto aprovado. Mantenha `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` vazias.

### Decisão de CORS

Deixe `CORS_ORIGINS` **vazia** enquanto a web usar o catálogo exportado e dispensar a API. A API continua acessível por `curl`, pelo smoke e pela documentação OpenAPI em `/docs`. Se um cliente de navegador passar a usar a API, preencha a lista com origens HTTP(S) na forma serializada pelo navegador, separadas por vírgula. Use host minúsculo, portas numéricas não padrão, sem barra, consulta, fragmento, credenciais ou espaços internos. Entradas malformadas impedem a inicialização. O middleware compara a origem por igualdade e omite `Access-Control-Allow-Credentials`.

## Comandos e saídas da implementação original

As saídas desta seção são do ensaio anterior à revisão T2. [Comandos e saídas da rodada de correções](fix-t2.md#comandos-e-saídas)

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

Depois da revisão, o scanner também reconhece o formato de chave Etherscan, URLs autenticadas de dRPC, GetBlock e outras URLs HTTP/RPC com credenciais. A heurística de hex usa uma lista fixa de fingerprints de valores públicos encontrados na build e atribuídos a fontes de dependências do lockfile. A árvore local de código e as dependências instaladas não adicionam exceções. As isenções do Next se limitam aos campos de preview e `routeCache.key` específicos. Os canários são procurados nos bytes de todos os arquivos, incluindo binários e extensões desconhecidas, exceto nos diretórios `cache/` e `dev/` do topo de `.next`. Os achados indicam o arquivo e o tipo, sem exibir o valor.

No teste original com canários, a build recebeu cinco valores descartáveis de servidor e um explorador fictício como controle positivo. Na versão atual, a validação anterior à compilação recusa o explorador fictício. Abaixo estão as saídas anteriores à revisão.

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

O supervisor integra as correções e aprova o SHA e a configuração de cada publicação. Para a web, rode `npm ci`, `npm run build` e `node scripts/check-web-bundle.mjs` localmente no SHA aprovado, com as mesmas variáveis públicas do release.

### Railway (API)

1. Confirme no painel o plano e o custo autorizados. Use **New Project → Empty Project**, depois **+ Create → Empty Service**. Mantenha a fonte Git desconectada enquanto configura o serviço e o controle de publicação.
2. Defina o fluxo antes de qualquer conexão da fonte.
   - **Publicação manual com Git desconectado.** Use a CLI da Railway com o serviço selecionado, a partir da raiz de uma árvore limpa do SHA autorizado. Confira o projeto, o ambiente, o serviço e o conteúdo de origem antes de executar `railway up`. A autorização vale para aquele SHA e para aquele deploy.
   - **Integração Git com deploys por push desativados.** Desabilite o gatilho e confirme a configuração antes de conectar o repositório. Conecte com autorização explícita para o primeiro deploy, que a própria conexão pode disparar. Depois, acione cada publicação manualmente para o SHA autorizado.
   - **Integração cujo painel exige conectar a fonte primeiro.** Antes de conectar, crie e proteja um branch dedicado, por exemplo `deploy/api`, no SHA aprovado. Restrinja atualizações ao fluxo de release com autorização explícita por SHA, incluindo merges, pushes diretos e automações. Remova desvios às regras de proteção. Conecte somente esse branch e apenas com autorização para o primeiro deploy. Se o plano ou o repositório não permitir impor a proteção, mantenha a fonte desconectada e use o fluxo manual. O branch `main` e os branches de desenvolvimento ficam fora desse fluxo.
3. No serviço, abra **Settings**:
   - **Source → Root Directory:** deixe vazio para usar a raiz do repositório com `.dockerignore`. O Dockerfile copia os arquivos Python e Solidity de que a API precisa.
   - **Config-as-code → Railway Config File:** `/apps/api/railway.json`. Ele define builder `DOCKERFILE`, `dockerfilePath: apps/api/Dockerfile`, `healthcheckPath: /health` e `healthcheckTimeout: 60`.
   - **Networking:** não defina porta; a Railway injeta `PORT` e o Uvicorn usa esse valor. Depois do primeiro deploy, use **Generate Domain** para obter `https://<servico>.up.railway.app`.
   - **Deploy:** uma réplica. Se o painel oferecer "Serverless" (suspender sem tráfego), ative-o para economizar crédito.
4. Em **Variables**, defina `RAILWAY_DOCKERFILE_PATH=apps/api/Dockerfile` (redundância caso o arquivo de configuração não seja lido) e `CORS_ORIGINS` vazia. Não defina `DATABASE_URL` nem `OPENAI_*`.
5. Confira o controle do passo 2, o SHA e a autorização antes da primeira publicação. Se usar a integração Git, dê ao app Railway acesso somente ao repositório `Glina_Solution` e só então conecte a fonte escolhida.
6. Confira o SHA implantado e o Dockerfile `apps/api/Dockerfile` nos logs. Confirme que o builder aplicou `.dockerignore` e inspecione os arquivos da aplicação na imagem em relação aos `COPY`. Rode `node scripts/smoke-api.mjs https://<servico>.up.railway.app --cors-denied=https://exemplo.invalid`.

### Vercel (web)

1. Em vercel.com, entre com o GitHub no plano Hobby e dê ao app da Vercel acesso somente a `Glina_Solution`.
2. **Add New… → Project → Import** `Joao-Victor-Rangel/Glina_Solution`.
3. Confirme a configuração antes do primeiro build:
   - **Root Directory:** **Edit** e escolha `apps/web`. Mantenha marcada a opção de incluir arquivos fora da Root Directory na build.
   - **Framework Preset:** Next.js. Build e install vêm de `vercel.json` (`npm run build`, `npm ci`); não sobrescreva.
   - **Node.js Version:** 24.x, a mesma da CI. Se a tela de importação não oferecer esse ajuste, configure o projeto antes de iniciar o primeiro build.
   - **Environment Variables:** `NEXT_TELEMETRY_DISABLED=1`. Desative a exposição automática de variáveis de sistema com prefixo `NEXT_PUBLIC_`. Para modo on-chain, use as variáveis aprovadas nos ambientes que serão publicados.
4. Use **Deploy** apenas após autorização para a primeira versão. `git.deploymentEnabled: false` mantém desabilitado o gatilho Git por push.
5. Para um **commit novo**, inicie um novo deployment manual do SHA aprovado. Pela CLI, use a raiz de um checkout limpo do SHA com o projeto vinculado. O comando `vercel --prod` publica em produção e requer autorização. Confira o SHA nas informações do deployment.
6. Use **Redeploy** para reconstruir a revisão selecionada, por exemplo após alterar as variáveis. Confira o SHA selecionado e obtenha autorização para o rebuild.
7. Confira `/`, `/explicacoes`, `/docs/review-log.md` e o aviso de demonstração. Com o deployment T1 já verificado, use MetaMask em Sepolia e confira a auditoria.

## Custos

- **Railway:** o serviço consome o crédito único de US$ 5 do Trial por memória, CPU e tráfego enquanto estiver ativo. A API é pequena (cerca de 50 MB residentes medidos localmente, CPU quase nula em repouso). Pela ordem de grandeza dos preços de uso, o custo deve ficar em poucos dólares por mês, mas confirme os valores e as condições do Trial no painel antes de autorizar. Confira também no painel o que acontece quando o crédito acaba e se há limite de gasto configurável. Para limitar o gasto: uma réplica, suspensão sem tráfego quando disponível, nenhum banco e remoção do serviço depois da avaliação.
- **Vercel Hobby:** gratuito, restrito a uso pessoal e não comercial. O site é todo estático (sem funções), então o consumo se limita a builds e tráfego. Confira no painel os limites mensais do Hobby.

## Riscos

1. **Imagem Docker não construída localmente.** Sem Docker, o `pip install` sobre `python:3.12.10-slim` e o `USER 10001` não foram exercitados. O layout de arquivos, as importações sem numpy e scipy, as versões fixadas e o healthcheck foram verificados fora do contêiner. O primeiro build na Railway, ou um `docker build -f apps/api/Dockerfile .` em outra máquina, fecha essa lacuna.
2. **Filtro do contexto no builder da Railway.** O `.dockerignore` da raiz reduz o contexto conforme o Docker. Os `COPY` limitam a imagem aos arquivos explícitos e aos tipos esperados. Se o builder ignorar o filtro, o contexto pode incluir toda a origem, inclusive arquivos locais no fluxo CLI, e qualquer arquivo novo que corresponda aos globs pode entrar na imagem. Confirme o filtro e inspecione o conteúdo da imagem antes de abrir o acesso público.
3. **API pública sem autenticação nem limite de taxa.** As entradas têm tamanho limitado (24 dígitos, campos fixos) e o cálculo é leve, mas tráfego abusivo consome o crédito. A mitigação é operacional: acompanhar o uso, suspender o serviço ou removê-lo depois da avaliação.
4. **Variáveis públicas usadas por engano.** A validação antes da compilação restringe as entradas aprovadas. A varredura local procura formatos conhecidos e canários fornecidos pelo operador. Revise as variáveis efetivas em cada publicação.
5. **Primeira publicação.** O botão **Deploy** na Vercel e a conexão do repositório na Railway podem iniciar a primeira publicação. Exija autorização para o SHA antes de cada ação e estabeleça o controle de push da Railway antes de conectar.
6. **Termos do Hobby.** O uso deve continuar não comercial; uma versão comercial exige plano pago.
7. **Ajustes na Railway.** O deploy automático e a suspensão sem tráfego dependem do plano. Os nomes das opções no painel podem mudar; o passo a passo descreve a intenção de cada ajuste.

## Pendências

- Publicação real na Railway e na Vercel: depende de autorização explícita do usuário e da integração desta branch em `main`.
- Modo on-chain: depende dos endereços, do bytecode e da identidade dos contratos no deployment autorizado da T1. Até lá, a build aceita o modo demonstração.
- Build da imagem, confirmação do filtro na Railway, inspeção de conteúdo e smoke contra a URL publicada.
- Opcional: um passo na CI que rode `node scripts/check-web-bundle.mjs` depois do `npm run build`. Este passo não foi adicionado porque `.github/` está fora do escopo desta tarefa.
- Revisão das correções pelo supervisor antes do commit. [Revisão independente que motivou as correções](../reviews/review-t2.md)
