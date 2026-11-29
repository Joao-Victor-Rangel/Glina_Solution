# Glina Nexus — API R05

Na pasta `apps/api`, com a `.venv` já preparada, use PowerShell.

```powershell
$env:PYTHONPATH = (Resolve-Path ..\..\economics).Path
.\.venv\Scripts\python -m uvicorn glina_api.main:app --host 127.0.0.1 --port 8000
```

O Uvicorn usa `PYTHONPATH` para importar `glina_econ` diretamente do repositório. A inicialização lê `contracts/src/*.sol` do mesmo checkout. A interface OpenAPI fica em `/docs`.

Execute os testes com `.\.venv\Scripts\python -m pytest` a partir de `apps/api`. O `pytest.ini` configura a importação do motor econômico.

| Endpoint | Uso |
|---|---|
| `GET /health` | Confirma que a API respondeu com `{"status":"ok"}`. |
| `POST /explain` | Recebe um campo por pedido. Exemplos de corpo são `{"reason":"RECIPIENT_NOT_APPROVED"}`, `{"reason":3}`, `{"error":"TokenPaused"}` e `{"revert_data":"0xe7792495"}`. |
| `POST /quote` | Recebe `{"exemplo":true}` para o exemplo 6.1 ou um cenário de cálculo. Retorna `linhas`, `resultados` e `avisos` do motor econômico. |
| `GET /policies/catalogo` | Retorna as listas `motivos` e `erros` em português. |
| `POST /agente/proposta` | Recebe `{"objetivo":"...","carteira":"0x..."}` (carteira opcional) e devolve uma proposta refeita a partir da Sepolia: `modo`, `proposta` (valores, pernas, passos), `divergencias`, `explicacao` e `avisos`. HTTP 429 `LIMITE_DE_USO` com `Retry-After`; 503 `REDE_INDISPONIVEL`. |
| `POST /agente/negociacao` | Mesa de negociação: recebe `moeda`, `unidades`, `teto_comprador_centavos`, `piso_vendedor_centavos` (padrão: compra direta e resgate fictícios), `estilo_comprador`, `estilo_vendedor` e, opcionalmente, as duas carteiras. Responde NDJSON: um evento `mesa`, um `lance` por rodada e um `resultado` (acordo, faixa, ponto de Nash, valores, pernas e passos). Mesmos 429 e 503 da rota anterior. |
| `GET /agente/status` | Informa se a IA está configurada e com orçamento, lista as ferramentas de leitura e os estilos da mesa. |

Exemplo de cotação com entrada explícita.

```json
{"Q":100,"x":"6","preco_compra":"6.20","preco_recompra":"5.80","delta":"0.05","P":"5.85","F":"5.85"}
```

`Q` é a quantidade de moeda, `x` é a cotação de referência e `P` é o preço por unidade, ambos em BRL por unidade. `F` é a tarifa total em BRL. Informe os dois preços do canal direto ou substitua-os pelo par de spreads `s_b` e `s_v`. A penalidade `delta` e os spreads são frações (`0.05` equivale a 5%). A moeda padrão é `EUR`. Para calcular a margem incremental, informe `custos_variaveis`, `margem_primaria_perdida` e `receita_novos_clientes`. `reserva_comprador` e `reserva_vendedor` aceitam as alternativas efetivas em BRL, quando disponíveis.

Use texto com ponto decimal para preservar precisão. A entrada aceita até 24 dígitos, com até 12 antes e 12 depois do ponto. A resposta mantém valores decimais como texto. A formatação das substituições segue o motor econômico e pode abreviar casas decimais.

A API aceita os erros declarados em `contracts/src` com argumentos estáticos de endereço, inteiros sem sinal, enumerações e valores de 32 bytes. Os campos da falha são validados internamente. A resposta pública contém somente a mensagem de catálogo. Entradas inválidas retornam HTTP 422 com `detail.codigo` e `detail.mensagem`.

Explicações e cotação funcionam sem conexão de blockchain. Só o assistente de proposta lê a Sepolia, e apenas com `eth_call` e `eth_chainId`; ele não assina nem envia nada. A carteira e o contrato cuidam da assinatura e da execução.

### Variáveis do assistente de proposta

| Variável | Padrão | Uso |
|---|---|---|
| `OPENAI_API_KEY` | vazia | Sem ela o assistente usa a seleção determinística. Defina só no painel da Railway. |
| `OPENAI_MODEL` | `gpt-5-mini` | Modelo com suporte a ferramentas e saída estruturada. |
| `OPENAI_REASONING_EFFORT` | `low` | Esforço de raciocínio do modelo. |
| `OPENAI_PRECO_ENTRADA_USD_1M` / `OPENAI_PRECO_SAIDA_USD_1M` | `0.25` / `2` | Preço por milhão de tokens, usado no teto de gasto. |
| `AGENTE_TETO_USD` | `5` | Teto de gasto acumulado; ao atingir, cai na seleção determinística. |
| `OPENAI_NEGOCIACAO_ESFORCO` | `minimal` | Esforço de raciocínio de cada lance da mesa (um lance por chamada). |
| `AGENTE_GASTO_ARQUIVO` | `/tmp/glina-agente-gasto.json` | Onde o gasto fica salvo. Em `/tmp` ele zera a cada deploy, então defina também um limite de orçamento no projeto da OpenAI. |
| `SEPOLIA_READ_RPC_URL` | RPC público da Sepolia | RPC de leitura; não use URL com chave. | O cálculo usa o arredondamento do motor econômico. O mercado calcula seus próprios valores ao liquidar.

## Publicação na Railway

Crie um projeto e um serviço vazios. Deixe a fonte Git desconectada durante a configuração. Configure contexto na raiz do repositório, Dockerfile `apps/api/Dockerfile`, configuração `/apps/api/railway.json` e `CORS_ORIGINS` vazia. Se houver um cliente de navegador, use a lista de origens HTTP(S) na forma que o navegador serializa, com host minúsculo, sem porta padrão, barra, consulta ou fragmento.

Em serviços novos a Railway recusa `railway.json` (config as code foi substituída por `.railway/railway.ts`). Nesse caso, defina no serviço os mesmos valores: Dockerfile `apps/api/Dockerfile`, health check `/health` e timeout de 60 s. O serviço publicado (`https://api-production-929dd47c.up.railway.app`) foi configurado assim e recebeu o código por `railway up`, sem fonte Git.

Publique manualmente o SHA autorizado com o Git desconectado. Se usar integração Git, desligue deploys por push e confirme o ajuste **antes** de conectar. Se o painel só oferecer o ajuste após conectar, proteja antes um branch dedicado, como `deploy/api`, e permita alterações apenas pelo fluxo de release com autorização explícita para cada SHA. Conecte somente esse branch, com autorização para o primeiro deploy. Se a proteção estiver indisponível, mantenha a fonte desconectada.

O roteiro detalha a conferência do SHA, do contexto Docker e do smoke. [Infraestrutura pública T2](../../docs/reports/t2-infra-publica.md#railway-api)
