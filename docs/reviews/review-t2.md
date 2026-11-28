# Revisão independente da T2

**Branch:** `feat/p0-public-infra`  
**Commit:** `a841d600a0663e753c773e1e8576ccc456220250`  
**Base local:** `origin/main` em `4ef65d1451611535829b5b8cd2f837bfb1a8f41c`  
**Parecer:** a publicação manual do conjunto deve aguardar a correção do roteiro de implantação da Railway. Há **1 achado que bloqueia publicação**, **4 para corrigir antes da entrega** e **3 observações**. Para habilitar o modo on-chain, a publicação também depende dos endereços Sepolia da T1 e da verificação do deployment. Toda publicação segue sujeita a autorização explícita.

## Achados

1. **Bloqueia publicação — O roteiro da Railway habilita a fonte antes de estabelecer o controle de publicação.**  
   **Local:** `docs/reports/t2-infra-publica.md:177`, `docs/integracao-servicos.md:73` e `apps/api/railway.json:2`.  
   **Cenário:** o operador autoriza um primeiro deploy, conecta `main` e só então procura o controle para desligar deploys por push. Caso a integração comece a acompanhar o branch nesse momento, um push entre a conexão e o ajuste pode disparar outro deploy. Se o plano não oferecer o controle, o serviço já estará conectado ao branch de desenvolvimento quando o operador descobrir isso. O arquivo de configuração cobre imagem e saúde.  
   **Correção sugerida:** estabelecer a política antes de conectar a fonte. Desabilitar a publicação automática previamente quando disponível. Usar desde a primeira conexão um branch dedicado ao release se o painel exigir que a fonte seja conectada primeiro, restringindo atualizações desse branch aos commits autorizados.

2. **Corrigir antes da entrega — A varredura por padrões deixa passar famílias de credenciais.**  
   **Local:** `scripts/check-web-bundle.mjs:51–73,110–112,150–164`, `apps/web/src/config.ts:35–38` e `docs/reports/t2-infra-publica.md:13,138–140,165`.  
   **Cenário:** se uma chave opaca de outro provedor ou a chave de um RPC com formato de endpoint fora da lista entrar em uma variável pública, ela pode aparecer como literal no JavaScript, sem o nome da variável. As regras dependem de prefixo, formato ou atribuição reconhecível. Uma chave Etherscan isolada e endpoints autenticados de provedores como dRPC ficam sem detecção dedicada. A heurística também descarta todos os hex de 64 caracteres com até quatro símbolos distintos sem verificar a procedência. Em particular, a validação da URL em `config.ts` acontece depois de o valor público ser incorporado à build.  
   **Correção sugerida:** validar antes da compilação o conjunto de variáveis públicas e seus valores aprovados, especialmente o explorador e os endereços. Ampliar a cobertura dos formatos em uso, exercitar cada família com valores sintéticos e descrever a varredura como complementar à aprovação da configuração efetivamente usada na publicação.

3. **Corrigir antes da entrega — As exceções do scanner têm alcance maior que o descrito.**  
   **Local:** `scripts/check-web-bundle.mjs:34–41,76–85,93–106,119–164,249–264` e `docs/reports/t2-infra-publica.md:140`.  
   **Cenário:** a procedência inclui arquivos no disco sob `src/` sem consultar o índice Git. Se uma etapa local gerar ali um arquivo com um valor de configuração, o mesmo hex na saída pode ser aceito por procedência. Nas exceções do Next, os campos esperados são lidos, mas o valor encontrado é isentado em qualquer posição do mesmo arquivo, inclusive outro campo de um manifesto ou metadado. A busca por canário ocorre apenas nos arquivos selecionados pelo filtro de extensões e sem bytes NUL. As exclusões `cache/` e `dev/` só afetam o topo de `.next` e são coerentes com a saída de produção local observada. O empacotamento do provedor ficou sem verificação.  
   **Correção sugerida:** restringir a procedência do código à árvore do commit e a das dependências ao conteúdo instalado de forma reproduzível. Limitar isenções do Next às ocorrências nos campos esperados. Fazer também a busca literal de canários nos bytes de todo o artefato publicável e testar as fronteiras dessas exclusões.

4. **Corrigir antes da entrega — A rede da carteira é verificada, mas a origem do endereço configurado fica sem validação.**  
   **Local:** `apps/web/src/config.ts:22–32`, `apps/web/src/components/session.tsx:96–100`, `apps/web/src/components/audit.tsx:14–30`, `apps/web/tests/pages.test.tsx:32–37` e `apps/web/tests/chain.test.ts:12–58`.  
   **Cenário:** com a carteira em Sepolia, um endereço sintaticamente válido copiado de outro deployment é aceito e recebe um link de Sepolia. A interface consulta esse endereço. Sem bytecode compatível, a chamada pode falhar depois da tentativa. Se houver outro contrato compatível no mesmo endereço, a leitura pode aparecer normalmente. A suíte cobre as páginas em demonstração e chamadas com provedor simulado, com lacunas para endereço inválido, endereço zero e divergência da rede da carteira na sessão.  
   **Correção sugerida:** confrontar os endereços com um manifesto aprovado da T1 que associe contrato e chain ID. Conferir bytecode e identidade quando aplicável antes de liberar o módulo on-chain. Acrescentar testes para configuração inválida, zero, inconsistência no manifesto e carteira na rede errada.

5. **Corrigir antes da entrega — O smoke aceita regressões no corpo de respostas HTTP corretas.**  
   **Local:** `scripts/smoke-api.mjs:72–76,95–121,124–146` e `apps/api/glina_api/main.py:108–135,221–237`.  
   **Cenário:** a cotação explícita com HTTP 200 e uma lista `linhas` não vazia passa mesmo sem `resultados` ou `avisos`. A consulta por revert aceita qualquer `codigo` textual, e as respostas de erro aceitam códigos incorretos e até strings vazias. A API real passou o smoke e o script falhou nas diferenças de status e CORS exercitadas.  
   **Correção sugerida:** compartilhar as verificações de contrato entre as duas cotações, validar o código esperado do revert e de cada 4xx e exigir mensagem não vazia. Incluir um caso de regressão com HTTP 200 e corpo incompleto.

6. **Observação — Roteiro Vercel depende de configurações no painel e precisa distinguir release novo de redeploy.**  
   **Local:** `apps/web/vercel.json:3–6`, `apps/web/README.md:46–51` e `docs/reports/t2-infra-publica.md:185–191`.  
   **Cenário:** as opções versionadas de framework, instalação, build e Git são coerentes com o objetivo. A inclusão de `docs/` e a seleção do Node ficam fora do arquivo. O roteiro fixa Node 24.x após o primeiro build. Em um release futuro, escolher Redeploy em um deployment antigo pode reconstruir o commit anterior.  
   **Correção sugerida:** confirmar Root Directory, inclusão de arquivos externos e versão do Node antes do primeiro build autorizado. Explicitar o fluxo manual para um commit novo e conferir o SHA da implantação. Usar Redeploy quando a intenção for reconstruir a revisão selecionada.

7. **Observação — A ausência do ignore específico amplia o contexto e o conteúdo elegível para COPY.**  
   **Local:** `apps/api/Dockerfile:8–11`, `apps/api/Dockerfile.dockerignore:1–24` e `docs/reports/t2-infra-publica.md:201`.  
   **Cenário:** a árvore rastreada atual nas três pastas copiadas contém os tipos esperados. Se o builder desconsiderar o ignore específico, o contexto pode conter toda a árvore de origem e os três `COPY` de diretórios podem carregar arquivos extras que venham a ser incluídos nessas pastas. Em build com contexto local, a ausência de um arquivo no Git por si só também não o exclui do contexto Docker.  
   **Correção sugerida:** confirmar o filtro de contexto no builder e conferir a lista de arquivos na imagem. Se o ignore específico não for aplicado, versionar um filtro efetivo na raiz ou restringir de outro modo a montagem do contexto da API. Ajustar a ressalva do relatório para distinguir a árvore rastreada atual de futuras builds.

8. **Observação — A validação do CORS aceita origens malformadas que nunca correspondem à origem do navegador.**  
   **Local:** `apps/api/server.py:11–25`, `apps/api/tests/test_server.py:34–75` e `docs/reports/t2-infra-publica.md:54`.  
   **Cenário:** com CORS ativado, `urlsplit` aceita uma origem com porta não numérica, espaço interno no host ou `?` final sem consulta. A aplicação inicia com a string original e o middleware compara por igualdade. Uma entrada malformada causa recusa silenciosa da origem pretendida, sem ampliar permissões. O padrão vazio continua sem liberar origens.  
   **Correção sugerida:** validar a porta, rejeitar espaços internos e delimitadores vazios e exigir ou normalizar uma origem na forma que o navegador serializa. Acrescentar casos de fragmento, porta inválida, delimitador vazio e espaço interno aos testes.

## Cobertura e evidência local

Windows, PowerShell, Node `v24.18.0`, npm `11.16.0` e Python `3.12.10`. Leitura e comparação com `git rev-parse HEAD origin/main`, `git diff --stat origin/main...HEAD`, `git diff origin/main...HEAD` para os arquivos de configuração e documentação, leitura numerada dos scripts e `git grep` para variáveis, importações e testes. O diff abrange 9 arquivos, com 828 inserções e 10 exclusões. `git diff --check origin/main...HEAD` retornou 0.

### Web

- `git grep` encontrou dez leituras de `process.env` em `apps/web/src/config.ts:10–17,30,35`. As dez são públicas e estão na tabela de `apps/web/README.md:20–29` e em `.env.example:55–64`. A busca do código próprio de produção não indicou injeção de variáveis privadas. `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` estão documentadas como reservadas. `NEXT_TELEMETRY_DISABLED` configura a ferramenta.
- Em `config.ts:22–32`, os oito endereços vazios ou só com espaços ativam a demonstração. Incluir um endereço inválido ou zero sai da demonstração e deixa o endereço indisponível, com aviso em `shell.tsx:62–64`. O provedor injetado fica inativo no modo demonstração. Em modo on-chain, a sessão libera os clientes quando a carteira informa o chain ID configurado e a configuração de rede é válida.
- Exportei `apps/web` e os três Markdown com `git archive` para `%TEMP%\codex-review-t2`, extraí com `tar.exe` e copiei o `node_modules` local com `robocopy /E /XJ` (saída 1, arquivos copiados). Usei `NEXT_TELEMETRY_DISABLED=1` e retirei da sessão os valores `NEXT_PUBLIC_*` herdados. Os dados e as ABIs já versionados são entradas locais. A build final só precisou da árvore web e dos três Markdown. Os scripts de regeneração e a suíte de testes têm dependências adicionais.
- `npm.cmd run typecheck` saiu com 0. `npm.cmd test` inicialmente retornou `1 failed | 46 passed (47)` porque a cópia mínima não incluía `economics/twin/out/default/resumo.csv`. Depois de copiar esse arquivo rastreado, a execução retornou `Test Files 4 passed (4)`, `Tests 47 passed (47)`, saída 0.
- `npm.cmd run build`, com uma variável de servidor fictícia e um explorador público fictício, retornou 0. A build limpa posterior, com apenas web e Markdown, também retornou 0 e emitiu as linhas abaixo. Na cópia temporária sem `docs/`, o mesmo comando retornou 1 com `ENOENT` em `route.ts:15` e interrompeu a pré-renderização.

```text
▲ Next.js 16.4.6 (Turbopack)
✓ Generating static pages using 12 workers (13/13) in 1874ms
├   /docs/[...arquivo]
│ ├ ● /docs/reports/gas.md
│ ├ ● /docs/review-log.md
│ └ ● /docs/privacidade-onchain.md
```

```text
Error occurred prerendering page "/docs/reports/gas.md".
Error: ENOENT: no such file or directory
Export encountered an error on /docs/[...arquivo]/route: /docs/reports/gas.md, exiting the build.
⨯ Next.js build worker exited with code: 1 and signal: null
```

### Varreduras

| Comando | Saída observada |
| --- | --- |
| `node scripts/check-secrets.mjs` antes de gravar este parecer | `Varredura local: 250 arquivos de texto, 0 linhas suspeitas.` Saída 0. O Git avisou sobre permissão de leitura de seu ignore global e de `apps/api/.pytest_cache/`. |
| `node scripts/check-web-bundle.mjs --self-test` | `Autoteste: 9 achados plantados detectados, 0 falsos positivos nos controles.` Saída 0. |
| `node scripts/check-web-bundle.mjs` e `node scripts/check-web-bundle.mjs <.next temporária da build limpa>` | Ambos `363 arquivos de texto (82 publicos), 10.8 MiB, 0 canarios, 0 achados.` Saída 0. A procedência aceitou 47 valores distintos em 7465 arquivos. Foram ignorados 4 valores de preview e 13 hashes routeCache em ambos. |
| `node scripts/check-web-bundle.mjs <.next temporária> "--canary=<marcador de servidor>"` | `363 arquivos de texto (82 publicos), 10.8 MiB, 1 canarios, 0 achados.` Saída 0. |
| `node scripts/check-web-bundle.mjs <.next temporária> "--canary=<marcador público>"` | `363 arquivos de texto (82 publicos), 10.8 MiB, 1 canarios, 2 achados.` Saída 1. Um em `server/chunks/ssr/_13wsj51aoujzc._.js` e um em `static/chunks/3znyufghvfm5s.js [publico]`, ambos rotulados `valor canario encontrado`. |
| `node scripts/check-web-bundle.mjs <diretório temporário inexistente>` | `Build do Next nao encontrada`. Saída 2. |

Gerei os marcadores com `[guid]::NewGuid().ToString('N')` na sessão de build, usando `GLINA_REVIEW_SERVER_ONLY` e `NEXT_PUBLIC_EXPLORER_URL` com domínio fictício `.example.invalid`. Os valores foram omitidos. A primeira captura do controle público foi interrompida pelo tratamento de stderr do PowerShell. Reexecutei o scanner contra a mesma build com o mesmo marcador, obtido do chunk estático, e capturei a saída 1 completa. A build final foi feita com os marcadores removidos do ambiente. Uma busca literal em todos os arquivos da build final terminou sem encontrar ocorrências. A política de execução bloqueou a remoção das pastas temporárias e do cache de compilação. O conteúdo interno de caches comprimidos ficou sem verificação.

### API, imagem e CORS

- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp <pasta temporária>`, executado de `apps/api` com CORS vazio, retornou `74 passed, 1 warning in 3.03s`, saída 0. O aviso refere-se ao uso de `httpx` pelo TestClient do Starlette.
- `git archive` e `tar.exe` montaram um layout temporário com as fontes rastreadas alcançadas pelos `COPY`. Com `PYTHONPATH=<layout>/economics`, a importação de `server:app` e o confronto das versões com `importlib.metadata` retornaram `Pinned dependencies: 16 mismatches: []`. O venv continha numpy e scipy. Em outra execução, bloqueei ambas em `sys.modules` antes de importar a app. `GET /health` retornou HTTP 200 com `{"status":"ok"}` e `POST /quote` com o exemplo retornou HTTP 200 e 18 linhas, saída 0. A API importa pricing e quote_example, que não dependem dos módulos de simulação nem de matching.
- O Dockerfile define `USER 10001:10001`, inicializa `uvicorn server:app` em `0.0.0.0:${PORT:-8000}` e configura `/health` na mesma porta. A inicialização local usou loopback. O comando Python do `HEALTHCHECK` retornou 0 com `PORT=18017`. O arquivo Railway aponta para o Dockerfile relativo à raiz e configura `/health` com 60 segundos de timeout. O caminho de configuração descrito, `/apps/api/railway.json`, é coerente com esse contexto.
- A lista CORS é exata e ignora espaços nas extremidades das entradas. Os testes cobrem lista vazia, origens parecidas, `null`, curingas, caminhos, consulta, usuário na URL e ausência de `Access-Control-Allow-Credentials` no preflight permitido. A chamada local de `configured_origins()` confirmou que espaço externo é removido e fragmento não vazio é rejeitado. Consulta vazia, porta não numérica, espaço interno no host e grafia não canônica com maiúsculas foram aceitos.

| Comando ou condição | Saída observada |
| --- | --- |
| `python -m uvicorn server:app --host 127.0.0.1 --port 18017` com CORS vazio, depois `node scripts/smoke-api.mjs http://127.0.0.1:18017 --cors-denied=https://exemplo.invalid` | `13/13 verificacoes passaram.` Preflight 400 sem allow-origin. Saída 0. |
| Mesmo Uvicorn na porta 18018 com `CORS_ORIGINS=http://localhost:3100`, depois `node scripts/smoke-api.mjs http://127.0.0.1:18018 --cors-allowed=http://localhost:3100 --cors-denied=https://exemplo.invalid` | `14/14 verificacoes passaram.` Preflight 200 e origem ecoada para a permitida. Preflight 400 sem allow-origin para a negada. Saída 0. |
| `node scripts/smoke-api.mjs http://127.0.0.1:18017 --cors-allowed=http://localhost:3100` | `FALHA CORS permitido para http://localhost:3100: preflight HTTP 400`, `12/13 verificacoes passaram.` Saída 1. |
| `node scripts/smoke-api.mjs http://127.0.0.1:18017/openapi.json` | `FALHA GET /health: HTTP 404`, `1/12 verificacoes passaram.` Saída 1. |
| `node scripts/smoke-api.mjs http://127.0.0.1:18017`, após encerrar ambos os servidores locais | `fetch failed (ECONNREFUSED)`, `0/12 verificacoes passaram.` Saída 1. |
| `node scripts/smoke-api.mjs ftp://x` | `A URL base deve usar http ou https.` Saída 2. |

Nos smokes válidos, `POST /explain {}` retornou HTTP 422 com `ENTRADA_INVALIDA` e `POST /explain` com motivo desconhecido retornou HTTP 422 com `MOTIVO_DESCONHECIDO`. Cotação negativa e JSON malformado retornaram HTTP 422 com `ENTRADA_INVALIDA`. O smoke verificou a presença textual de `detail.codigo` e `detail.mensagem` em todos esses casos.

## Limites da revisão

- Usei dependências web já instaladas para manter o ensaio offline. A instalação limpa com `npm ci` ficou sem reprodução. A classificação de rotas é da build Next local. O empacotamento, o ajuste de Root Directory e o controle de deploy por push da Vercel ficaram sem verificação no provedor.
- Docker não estava disponível no PATH. A instalação Linux sobre a imagem base, a execução como UID 10001 e a aplicação do arquivo de ignore pelo builder Railway ficaram sem teste em contêiner. O smoke e a verificação de importações exercitaram o layout copiado no Windows.
- O roteiro original registra os resultados principais reproduzidos aqui. As medições de tempo e memória dele são locais. Os custos e condições comerciais dependem de confirmação nos painéis. Para repetir o experimento do relatório original com vários canários e o layout da imagem, é preciso montar os arquivos indicados e gerar os marcadores no ambiente de build. A reprodução desta revisão usou um marcador privado fictício e um controle público.
- A rede Sepolia, os endereços da T1, as condições dos planos e o comportamento dos painéis ficaram fora do ensaio offline. Nenhum provedor externo foi acessado e nenhuma publicação ou transação foi realizada.

O Git mostrou este parecer como `?? docs/reviews/review-t2.md`. `git diff --quiet HEAD --` retornou 0. A varredura após a inclusão do parecer retornou `Varredura local: 251 arquivos de texto, 0 linhas suspeitas.`
