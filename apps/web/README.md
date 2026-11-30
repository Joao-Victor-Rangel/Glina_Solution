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
| `NEXT_PUBLIC_CHAIN_ID` | Vazio ou `11155111` (Sepolia). |
| `NEXT_PUBLIC_EXPLORER_URL` | Vazio ou `https://sepolia.etherscan.io`, com barra final opcional. |
| `NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS` | Registro de credenciais. |
| `NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS` | Contrato de cotas. |
| `NEXT_PUBLIC_EUR_ADDRESS`, `NEXT_PUBLIC_USD_ADDRESS`, `NEXT_PUBLIC_GBP_ADDRESS` | Um contrato `TokenizedCurrency` por moeda estrangeira. |
| `NEXT_PUBLIC_BRL_ADDRESS` | Contrato da moeda de pagamento, BRL de teste. |
| `NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS` | Oráculo para auditoria e consulta do histórico. Para a posição vigente a tela lê o oráculo ligado a cada moeda. |
| `NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS` | Contrato do mercado secundário. |

Use a MetaMask em Sepolia. A aplicação só libera o provedor injetado nessa rede com uma configuração aprovada. Cada carteira assina suas próprias operações. Em configuração parcial, os ativos e módulos disponíveis são consultados e a tela informa quando falta um endereço. No mercado, comprador e vendedor autorizam o contrato a mover o pagamento e a moeda negociada, respectivamente.

As referências do mercado configurado vêm das últimas negociações nos blocos consultados. Para comparar o total com o canal direto, informe seu custo de compra e seu valor líquido de resgate para a mesma quantidade.

Os modos são decididos na build, pois o Next copia `NEXT_PUBLIC_*` para o JavaScript do navegador.

| Modo | Configuração | Comportamento |
| --- | --- | --- |
| Demonstração | Todos os endereços vazios. `NEXT_PUBLIC_CHAIN_ID` e `NEXT_PUBLIC_EXPLORER_URL` podem ficar vazios. | Dados fictícios locais, aviso em cada tela, nenhuma leitura on-chain. Não exige carteira. |
| On-chain | Endereços da T1 conferidos em `src/data/deployment-t1.json` para a chain ID `11155111`. | A build recusa endereço inválido, zero ou divergente do contrato no manifesto. Leituras e assinaturas usam a carteira. |

O manifesto está vazio até haver evidência de um deployment Sepolia aprovado na T1. Depois de autorizado, confira a rede, os endereços, bytecode e identidade dos contratos com o procedimento da T1, registre a evidência no release e copie para o manifesto somente os endereços confirmados, nas chaves `identity`, `share`, `eur`, `usd`, `gbp`, `brl`, `oracle` e `market` que existirem nesse deployment. Deixe vazios os ativos ausentes.

`npm run build` verifica a configuração efetiva do Next antes de compilar, incluindo variáveis fornecidas pelo ambiente e por arquivos `.env*` carregados pelo Next. Só use as variáveis públicas da tabela. Mantenha `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` vazias. Qualquer valor em `NEXT_PUBLIC_*` usado pela web fica exposto ao navegador. Guarde chaves, tokens e URLs de RPC com chave fora dessa configuração.

## Publicação na Vercel

`vercel.json` fixa o preset Next.js, `npm ci` e `npm run build`, e desliga deploys automáticos por push (`git.deploymentEnabled: false`). Confirme os ajustes a seguir antes do primeiro build autorizado.

- **Root Directory:** `apps/web`.
- **Include files outside the root directory in the Build Step:** manter ativado (padrão). A rota `src/app/docs/[...arquivo]/route.ts` lê `docs/reports/gas.md`, `docs/review-log.md`, `docs/privacidade-onchain.md`, `docs/reviews/round-prover-1.md` e `docs/reviews/round-prover-2.md` da raiz do repositório durante a build e gera arquivos estáticos. Sem esses arquivos, a build falha ao pré-renderizar `/docs/...` em vez de publicar páginas vazias. Por isso, publique pela integração Git ou pela CLI executada na raiz do repositório, nunca enviando só a pasta `apps/web`.
- **Node.js:** 24.x, a mesma versão da CI.
- **Variáveis:** `NEXT_TELEMETRY_DISABLED=1` e, no modo on-chain, as variáveis da tabela acima, em Production e Preview. Desative a exposição automática de variáveis de sistema com prefixo `NEXT_PUBLIC_`. Alterar uma variável exige nova build.

Para um commit novo, inicie um deployment manual do SHA aprovado a partir da raiz de um checkout limpo e confira o SHA no deployment. Use **Redeploy** para reconstruir a revisão selecionada com autorização, por exemplo após uma mudança de variáveis.

Depois de validar a build com as mesmas variáveis públicas do release, rode `node scripts/check-web-bundle.mjs` na raiz. A varredura procura formatos de credenciais conhecidos e complementa a conferência da configuração efetiva.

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
