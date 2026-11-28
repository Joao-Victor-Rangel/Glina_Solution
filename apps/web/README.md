# Glina Nexus Web

Interface em português para cotas e moedas de teste, mercado, gestão de regras, lastro, Digital Twin, auditoria e explicações de falhas. Use Node.js e as dependências do lockfile da aplicação.

## Como rodar

Com as dependências disponíveis, execute a partir de `apps/web` em PowerShell:

```powershell
$env:NEXT_TELEMETRY_DISABLED = '1'
npm run dev
```

Abra `http://localhost:3100`. Os comandos `npm run typecheck`, `npm test` e `npm run build` verificam a aplicação. Para servir a build, mantenha `NEXT_TELEMETRY_DISABLED=1` e execute `npm run start`.

## Ambiente e carteira

Copie `.env.example` para `.env.local` para configurar os contratos. O Next inclui essas variáveis públicas na build. Reinicie o servidor de desenvolvimento ou gere uma nova build ao alterá-las.

| Variável | Valor esperado |
| --- | --- |
| `NEXT_PUBLIC_CHAIN_ID` | Identificador decimal da rede de teste. O padrão é Sepolia, `11155111`. |
| `NEXT_PUBLIC_EXPLORER_URL` | URL HTTPS opcional de um explorador com caminhos `/address/` e `/tx/`. A Sepolia tem um explorador padrão. |
| `NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS` | Registro de credenciais. |
| `NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS` | Contrato de cotas. |
| `NEXT_PUBLIC_EUR_ADDRESS`, `NEXT_PUBLIC_USD_ADDRESS`, `NEXT_PUBLIC_GBP_ADDRESS` | Um contrato `TokenizedCurrency` por moeda estrangeira. |
| `NEXT_PUBLIC_BRL_ADDRESS` | Contrato da moeda de pagamento, BRL de teste. |
| `NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS` | Oráculo para auditoria e consulta do histórico. Para a posição vigente a tela lê o oráculo ligado a cada moeda. |
| `NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS` | Contrato do mercado secundário. |

Use a MetaMask na rede configurada. A aplicação usa o provedor injetado para leitura e cada carteira assina suas próprias operações. Configure os endereços do mesmo deployment. Em configuração parcial, os ativos e módulos disponíveis são consultados e a tela informa quando falta um endereço. No mercado, comprador e vendedor autorizam o contrato a mover o pagamento e a moeda negociada, respectivamente.

As referências do mercado configurado vêm das últimas negociações nos blocos consultados. Para comparar o total com o canal direto, informe seu custo de compra e seu valor líquido de resgate para a mesma quantidade.

## Demonstração

Com todos os endereços vazios, o aviso **Demonstracao (dados ficticios)** aparece em cada tela. O modo usa dados locais de teste e reinicia o estado das operações ao recarregar ou sair da tela.

1. Em **Mercado**, faça uma proposta para a oferta em EUR e envie com os valores iniciais.
2. Escolha **Revisar aceite**. Confira o custo e os benefícios e clique em **Simular aceite**.
3. Para ver uma rejeição, repita com outra oferta e informe tarifa máxima zero. A explicação aparece após a tentativa de aceite.
4. Em **Carteira**, escolha **Testar destino indisponível** e **Verificar antes de enviar** para ver o bloqueio anterior à assinatura.

## Regenerar os dados

Os exemplos abaixo partem da raiz do repositório. As exportações usam as dependências locais e os arquivos de origem.

```powershell
Push-Location apps/api
.venv/Scripts/python -m glina_api.exportar ../web/src/data/explicacoes.json
$pricingPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = (Resolve-Path ../../economics).Path
.venv/Scripts/python ../web/scripts/export-pricing.py
$env:PYTHONPATH = $pricingPythonPath
Pop-Location

Push-Location contracts
$env:HARDHAT_DISABLE_TELEMETRY = 'true'
$env:npm_config_offline = 'true'
npx hardhat build
Pop-Location

Push-Location apps/web
node scripts/export-abi.mjs
node scripts/export-twin.mjs
Pop-Location
```

O Hardhat precisa do solc 0.8.28 disponível no cache para compilar em modo offline. O exportador do Twin usa `resumo.csv`, `sensibilidade.csv`, `estresse.csv` e `calibracao.csv` em `economics/twin/out/default/`. Para reproduzir os CSVs, consulte as instruções da pesquisa. O exportador de preços usa a memória do exemplo 6.1 fornecida pelo motor Python. [Pesquisa do Digital Twin](../../research/twin-resultados.md)

Para verificar a sincronização do catálogo, crie o diretório `out` na raiz e rode `.venv/Scripts/python -m pytest --basetemp ../../out/pytest-r05-web` em `apps/api`.
