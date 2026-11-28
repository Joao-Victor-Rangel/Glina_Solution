# Correções da revisão T2

Branch `feat/p0-public-infra`, sobre `a841d60`. A rodada foi executada offline, com tráfego apenas no loopback para o smoke e seus testes. Nenhuma publicação ou transação foi realizada. [Revisão T2](../reviews/review-t2.md)

## Achados

| Achado | Arquivos alterados | Como foi resolvido | Verificação |
| --- | --- | --- | --- |
| 1 · Railway pode começar a publicar por push antes do ajuste | `docs/integracao-servicos.md`, `apps/api/README.md`, `docs/reports/t2-infra-publica.md` | A fonte fica desconectada no fluxo manual. Para integração Git, o gatilho precisa estar desativado antes da conexão. Se o painel exigir a fonte primeiro, somente um branch dedicado e protegido pode ser conectado, com autorização por SHA desde o primeiro deploy. | Conferência dos três roteiros. O arquivo `apps/api/railway.json` cobre builder e healthcheck. O controle de push ficou no roteiro porque a configuração versionada local não comprova um campo para esse gatilho. |
| 2 · Formatos de credenciais e validação pública | `scripts/check-web-bundle.mjs`, `apps/web/{package.json,scripts/check-public-config.mjs,src/deployment-config.ts,tests/deployment-config.test.ts}` | O scanner cobre chave Etherscan, dRPC por caminho ou consulta, GetBlock, credenciais em URLs HTTP/RPC com host qualificado, tokens npm e chaves Stripe de teste. A build valida o ambiente efetivo do Next antes de compilar, com conjunto fechado de nomes e valores. | Autoteste com amostras geradas na hora, teste unitário da configuração e controle negativo com variável de ambiente e arquivo `.env.production.local`. |
| 3 · Exceções e cobertura por canários | `scripts/check-web-bundle.mjs`, `scripts/web-bundle-public-hex.mjs` | A lista fixa contém apenas os 48 valores públicos observados na build e rastreados a fontes de dependências nas versões do lockfile. Arquivos locais e alterações em dependências instaladas não ampliam as isenções. O Next recebe isenções por campo e ocorrência. Canários são procurados nos bytes, inclusive em binários e extensões desconhecidas. | Autoteste com fonte gerada, dependência alterada, hex de baixa diversidade, chaves repetidas em outros campos, JSON com campo duplicado, canário em campo de preview e arquivos dentro e fora dos diretórios excluídos. Varredura da build sem achados. |
| 4 · Vínculo entre contrato, endereço e rede da T1 | `apps/web/src/{config.ts,deployment-config.ts,data/deployment-t1.json,components/session.tsx}`, `apps/web/tests/{deployment-config.test.ts,chain.test.ts,session.test.tsx}`, `.env.example`, `apps/web/README.md` | Cada endereço configurado deve ter 20 bytes, ser diferente de zero e corresponder ao contrato no manifesto da Sepolia. A carteira precisa informar a mesma rede. O manifesto está vazio à espera da evidência do deployment T1. Configuração parcial é permitida para os contratos verificados e registrados. | Vitest cobre formato, zero, rede, manifesto malformado, endereço divergente, repetido ou trocado, e carteira que permanece na rede errada até reportar Sepolia. |
| 5 · Corpos de resposta aceitos com dados incompletos | `scripts/smoke-api.mjs`, `scripts/smoke-api.test.mjs` | As duas cotações usam a mesma checagem de `linhas`, `resultados` e `avisos`. A explicação por revert exige `TokenPaused`. Cada 4xx exige seu código exato e uma mensagem não vazia. | Teste local com HTTP 200 e cotação incompleta, revert com código incorreto e 4xx malformado. Smoke contra a API real ligada e desligada. |
| 6 · Primeiro build, novo deploy e redeploy na Vercel | `apps/web/README.md`, `docs/reports/t2-infra-publica.md`, `docs/integracao-servicos.md` | Root Directory, arquivos externos e Node 24.x são conferidos antes do primeiro build. Um commit novo exige um deployment manual do SHA aprovado. Redeploy reconstrói a revisão selecionada. | Conferência do roteiro e build local das rotas estáticas, incluindo os três documentos. |
| 7 · Filtro do contexto e conteúdo Docker | `.dockerignore`, `apps/api/Dockerfile.dockerignore` (movido para a raiz), `apps/api/Dockerfile`, `docs/reports/t2-infra-publica.md` | A lista de inclusão está no arquivo padrão da raiz. Os `COPY` usam caminhos explícitos ou globs por tipo e preservam o layout dos pacotes. | Conferência local dos quatro globs. O teste no builder e a inspeção da imagem dependem de Docker. |
| 8 · Origens CORS malformadas | `apps/api/server.py`, `apps/api/tests/test_server.py`, `apps/api/README.md`, `docs/reports/t2-infra-publica.md` | A origem HTTP(S) precisa corresponder à forma serializada pelo navegador. Porta, host e IP são validados. Consulta e fragmento, mesmo vazios, e outras grafias não canônicas impedem a inicialização. | Pytest para origens inválidas, IPv4, IPv6 e CORS vazio. Smoke com origem permitida e negada. |

## Comandos e saídas

Windows, PowerShell, Node 24.18.0, npm 11.16.0 e Python 3.12.10. Usei as dependências já instaladas. O `python` encontrado inicialmente no PATH apontava para uma instalação ausente. O executável da `.venv` funcionou e foi colocado no início do PATH para rodar o pytest.

### Web

Em `apps/web`, com `NEXT_TELEMETRY_DISABLED=1` e `npm_config_offline=true`.

```powershell
npm.cmd run typecheck
npm.cmd test
npm.cmd run build
```

```text
> typecheck
> tsc --noEmit

[typecheck] exit=0

> test
> vitest run


 RUN  v5.1.2 C:/Users/Joao Victor/.openclaw/glina-t2/apps/web


 Test Files  6 passed (6)
      Tests  56 passed (56)
   Start at  16:26:28
   Duration  10.38s (environment 58%, setup 19%, import 14%, tests 7%, transform 3%)

[test] exit=0

> build
> node scripts/check-public-config.mjs && next build

Configuração pública validada.
▲ Next.js 16.4.6 (Turbopack)
✓ Running next.config took 48ms

  Creating an optimized production build ...
✓ Compiled successfully in 834ms
  Running TypeScript ...
  Finished TypeScript in 6.1s ...
  Collecting page data using 12 workers ...
  Generating static pages using 12 workers (0/13) ...
  Generating static pages using 12 workers (3/13) 
  Generating static pages using 12 workers (6/13) 
  Generating static pages using 12 workers (9/13) 
✓ Generating static pages using 12 workers (13/13) in 6.3s
  Finalizing page optimization ...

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


○  (Static)  prerendered as static content
●  (SSG)     prerendered as static HTML (uses generateStaticParams)

[build] exit=0
```

Controle negativo em `apps/web`. O caminho fictício do explorador foi gerado em memória.

```powershell
$env:NEXT_PUBLIC_EXPLORER_URL = 'https://sepolia.etherscan.io/' + [guid]::NewGuid().ToString('N')
npm.cmd run build
```

```text
> build
> node scripts/check-public-config.mjs && next build

Configuração pública recusada: NEXT_PUBLIC_EXPLORER_URL.
Código de saída: 1
```

Também executei `node scripts/check-public-config.mjs` em uma cópia temporária do guard e seu módulo `@next/env`, com `NEXT_PUBLIC_CHAIN_ID=31337` em `.env.production.local`.

```text
Configuração pública recusada: NEXT_PUBLIC_CHAIN_ID.
exit=1
```

### Varredura da build

Da raiz, ambos com saída 0.

```powershell
node scripts/check-web-bundle.mjs --self-test
node scripts/check-web-bundle.mjs
```

```text
Autoteste: 24 achados plantados detectados, 0 falsos positivos nos controles.
Varredura da build: 363/370 arquivos de texto (82 publicos), 10.9 MiB, 0 canarios, 0 achados.
Hex de 64 caracteres aceitos: 48 valores publicos distintos; 4 ocorrencias em campos de preview e 13 em routeCache.key.
```

### API e CORS

Em `apps/api`, com `.venv/Scripts` no início do PATH.

```powershell
python -m pytest --basetemp "$env:TEMP/codex-fix-t2/pytest" -p no:cacheprovider
```

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\Joao Victor\.openclaw\glina-t2\apps\api
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collected 89 items

tests\test_api.py ........................................               [ 44%]
tests\test_explicacoes.py ....................                           [ 67%]
tests\test_exportar.py .                                                 [ 68%]
tests\test_server.py ............................                        [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Joao Victor\.openclaw\glina-t2\apps\api\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 89 passed, 1 warning in 2.11s ========================
Código de saída: 0
```

Da raiz.

```powershell
node --test scripts/smoke-api.test.mjs
```

```text
▶ contrato de corpo do smoke
  ✔ aceita respostas completas (286.5951ms)
  ✔ recusa cotação explícita incompleta mesmo com HTTP 200 (246.4139ms)
  ✔ recusa código de revert inesperado e código ou mensagem de erro inválidos (237.0644ms)
✔ contrato de corpo do smoke (771.4406ms)
ℹ tests 3
ℹ suites 1
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 910.7837
Código de saída: 0
```

Iniciei `server:app` por `uvicorn.Server(uvicorn.Config("server:app", host="127.0.0.1", port=0))` em `apps/api`, com `PYTHONPATH` apontando para `economics` e `CORS_ORIGINS=http://localhost:3100`. O Uvicorn escolheu a porta 61123 e encerrou normalmente antes da última chamada.

```text
INFO:     Started server process [32496]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:61123 (Press CTRL+C to quit)
node scripts/smoke-api.mjs http://127.0.0.1:61123
Smoke da API em http://127.0.0.1:61123
ok    GET /health (HTTP 200, 180 ms)
ok    POST /explain (motivo por nome) (HTTP 200, 11 ms)
ok    POST /explain (retorno de revert) (HTTP 200, 11 ms)
ok    POST /quote (exemplo 6.1) (HTTP 200, 18 ms)
ok    POST /quote (entrada explicita) (HTTP 200, 13 ms)
ok    GET /policies/catalogo (HTTP 200, 16 ms)
ok    POST /explain {} -> 422 (HTTP 422, 7 ms, 422 ENTRADA_INVALIDA)
ok    POST /explain motivo desconhecido -> 422 (HTTP 422, 7 ms, 422 MOTIVO_DESCONHECIDO)
ok    POST /quote Q negativo -> 422 (HTTP 422, 10 ms, 422 ENTRADA_INVALIDA)
ok    POST /quote JSON malformado -> 422 (HTTP 422, 5 ms, 422 ENTRADA_INVALIDA)
ok    GET /rota-inexistente -> 404 (HTTP 404, 15 ms, 404 ROTA_DESCONHECIDA)
ok    GET /explain -> 405 (HTTP 405, 16 ms, 405 METODO_INVALIDO)
12/12 verificacoes passaram.
exit=0
node scripts/smoke-api.mjs http://127.0.0.1:61123 --cors-allowed=http://localhost:3100 --cors-denied=https://exemplo.invalid
Smoke da API em http://127.0.0.1:61123
ok    GET /health (HTTP 200, 64 ms)
ok    POST /explain (motivo por nome) (HTTP 200, 41 ms)
ok    POST /explain (retorno de revert) (HTTP 200, 6 ms)
ok    POST /quote (exemplo 6.1) (HTTP 200, 17 ms)
ok    POST /quote (entrada explicita) (HTTP 200, 15 ms)
ok    GET /policies/catalogo (HTTP 200, 5 ms)
ok    POST /explain {} -> 422 (HTTP 422, 4 ms, 422 ENTRADA_INVALIDA)
ok    POST /explain motivo desconhecido -> 422 (HTTP 422, 5 ms, 422 MOTIVO_DESCONHECIDO)
ok    POST /quote Q negativo -> 422 (HTTP 422, 12 ms, 422 ENTRADA_INVALIDA)
ok    POST /quote JSON malformado -> 422 (HTTP 422, 2 ms, 422 ENTRADA_INVALIDA)
ok    GET /rota-inexistente -> 404 (HTTP 404, 1 ms, 404 ROTA_DESCONHECIDA)
ok    GET /explain -> 405 (HTTP 405, 14 ms, 405 METODO_INVALIDO)
ok    CORS permitido para http://localhost:3100 (HTTP 200, 16 ms, allow-origin ecoado)
ok    CORS negado para https://exemplo.invalid (HTTP 200, 17 ms, preflight 400, sem allow-origin)
14/14 verificacoes passaram.
exit=0
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [32496]
Uvicorn exit=0
node scripts/smoke-api.mjs http://127.0.0.1:61123
Smoke da API em http://127.0.0.1:61123
FALHA GET /health: fetch failed (ECONNREFUSED)
FALHA POST /explain (motivo por nome): fetch failed (ECONNREFUSED)
FALHA POST /explain (retorno de revert): fetch failed (ECONNREFUSED)
FALHA POST /quote (exemplo 6.1): fetch failed (ECONNREFUSED)
FALHA POST /quote (entrada explicita): fetch failed (ECONNREFUSED)
FALHA GET /policies/catalogo: fetch failed (ECONNREFUSED)
FALHA POST /explain {} -> 422: fetch failed (ECONNREFUSED)
FALHA POST /explain motivo desconhecido -> 422: fetch failed (ECONNREFUSED)
FALHA POST /quote Q negativo -> 422: fetch failed (ECONNREFUSED)
FALHA POST /quote JSON malformado -> 422: fetch failed (ECONNREFUSED)
FALHA GET /rota-inexistente -> 404: fetch failed (ECONNREFUSED)
FALHA GET /explain -> 405: fetch failed (ECONNREFUSED)
0/12 verificacoes passaram.
exit=1
```

### Contexto Docker

Conferi `Get-ChildItem -File -Path <glob>` para cada `COPY` por tipo e a presença de `.dockerignore` na raiz. A saída confirma os arquivos selecionados pelos globs locais.

```text
apps/api/glina_api/*.py -> 4 arquivos
economics/glina_econ/*.py -> 7 arquivos
economics/glina_econ/twin/*.py -> 5 arquivos
contracts/src/*.sol -> 6 arquivos
Docker indisponivel no PATH.
```

### Segredos no repositório

```powershell
node scripts/check-secrets.mjs
```

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
warning: could not open directory 'apps/api/.pytest_cache/': Permission denied
Varredura local: 260 arquivos de texto, 0 linhas suspeitas.
Código de saída: 0
```

## Pendências

- Confirmar o deployment Sepolia autorizado da T1, registrar os endereços e verificar bytecode e identidade dos contratos antes de preencher o manifesto. Até lá, a build aceita o modo demonstração.
- Construir e inspecionar a imagem com Docker, confirmar o filtro aplicado pelo builder da Railway e fazer o smoke após publicação autorizada. Docker estava indisponível no PATH.
- Confirmar nos painéis os controles de push, o primeiro build com os ajustes da Vercel e os respectivos SHAs. O empacotamento do provedor permanece fora da varredura local de `.next`. A instalação limpa por `npm ci` também ficou fora desta rodada offline.
