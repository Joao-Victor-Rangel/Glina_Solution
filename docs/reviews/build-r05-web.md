# R05 · Implementação da interface web

## Arquivos

| Parte | Arquivos |
| --- | --- |
| Páginas e navegação | `apps/web/src/app/`, `apps/web/src/components/` e `globals.css` |
| MetaMask e contratos | `apps/web/src/config.ts`, `src/lib/chain.ts`, `src/lib/contracts.ts`, `src/lib/transfer.ts`, `src/lib/market.ts` e `src/abi/` |
| Dados locais | `apps/web/src/data/{demo.ts,explicacoes.json,twin.json,preco-exemplo.json}` |
| Exportação | `apps/api/glina_api/exportar.py` e `apps/web/scripts/export-{abi,twin}.mjs`, `export-pricing.py` |
| Verificação | `apps/api/tests/test_exportar.py`, `apps/web/tests/` e `apps/web/vitest.config.ts` |
| Execução | `apps/web/README.md`, `apps/web/.env.example` e `apps/web/tsconfig.json` |

## Decisões

- O App Router usa um layout comum com aviso de demonstração. Configurações parciais usam os contratos fornecidos e informam as indisponibilidades. A conexão, as leituras e a assinatura passam pelo provedor injetado. O tema acompanha a preferência de cor do sistema.
- A carteira consulta `canTransfer` ou `canTransferFrom` e invalida a prévia ao editar os campos. Antes da assinatura, consulta as regras novamente e simula a chamada. A aplicação mostra o hash assim que a carteira envia a transação e atualiza o recibo após a confirmação.
- Os argumentos dos erros são descartados antes da exibição. O catálogo é exportado da API com o índice do enum, assinatura e seletor aplicáveis. A interface também explica os erros herdados de falta de papel administrativo e de permissão de transferência ERC-20.
- O mercado lê ofertas, propostas, termos e tarifa dos contratos. O comprador autoriza o total máximo em BRL e o vendedor autoriza a entrega da moeda. A confirmação usa o hash de termos exibidos. A tarifa é consultada antes do aceite e o contrato aplica o limite do comprador. A referência na rede é o último preço liquidado por moeda na janela consultada. O comparativo com o canal direto usa os valores informados na revisão. A memória do exemplo 6.1 vem de `glina_econ.pricing.quote`.
- A gestão consulta os papéis, o teto, os grupos, o limite de carência e as versões de cada ativo. Alterações e pausa são validadas pelo contrato. O lastro usa o oráculo ligado a cada moeda e consulta eventos por intervalo de blocos.
- O Twin carrega as quatro tabelas geradas a partir dos CSVs com as diferenças pareadas e seus intervalos. A tela registra que C otimiza somente a margem, que a grade para em 12% e que C reproduziu A no cenário central. A auditoria serve os três documentos do repositório e mostra comandos de reprodução. [Registro de revisões](../review-log.md)

## Comandos e saídas

Execução local no Windows, Node.js v24.18.0, dependências já instaladas. O Next foi executado com `NEXT_TELEMETRY_DISABLED=1`.

### Web, em `apps/web`

```text
$ npm run typecheck
> typecheck
> tsc --noEmit

$ npm test
> test
> vitest run


 RUN  v5.1.2 C:/Users/Joao Victor/.openclaw/glina-web/apps/web


 Test Files  4 passed (4)
      Tests  47 passed (47)
   Start at  10:14:20
   Duration  23.42s (import 52%, environment 25%, setup 11%, tests 8%, transform 3%)

$ npm run build
> build
> next build

▲ Next.js 16.4.6 (Turbopack)
✓ Running next.config took 44ms

  Creating an optimized production build ...
✓ Compiled successfully in 5.2s
  Running TypeScript ...
  Finished TypeScript in 26.4s ...
  Collecting page data using 12 workers ...
  Generating static pages using 12 workers (0/13) ...
  Generating static pages using 12 workers (3/13) 
  Generating static pages using 12 workers (6/13) 
  Generating static pages using 12 workers (9/13) 
✓ Generating static pages using 12 workers (13/13) in 3.5s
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
```

Os três comandos terminaram com código zero. Execute a checagem de tipos e a build em sequência. Uma execução concorrente coincidiu com a regeneração de `.next/types`. A checagem após a build passou.

### Exportações e testes de origem

```text
# Em contracts, com HARDHAT_DISABLE_TELEMETRY=true e npm_config_offline=true
$ npx hardhat build
Compiled 16 Solidity files with solc 0.8.28 (evm target: cancun)

# Em apps/web
$ node scripts/export-abi.mjs
$ node scripts/export-twin.mjs

# Em apps/api, com a pasta ../../out disponível
$ .venv/Scripts/python -m glina_api.exportar ../web/src/data/explicacoes.json
$ .venv/Scripts/python -m pytest --basetemp ../../out/pytest-r05-web
======================== 61 passed, 1 warning in 1.56s ========================

# Em apps/api, com PYTHONPATH apontando para economics/
$ .venv/Scripts/python ../web/scripts/export-pricing.py

# Em apps/api
$ .venv/Scripts/python -m pytest ../../economics/tests/test_pricing.py --basetemp ../../out/pytest-r05-pricing
...............................                                          [100%]
31 passed in 0.15s
```

Os exportadores concluíram sem saída. O aviso do pytest vem do cliente de testes Starlette usado pela suíte existente. A verificação da build encontrou o aviso de demonstração nos oito HTMLs e confirmou que os três relatórios de auditoria coincidem com os arquivos de origem. Nos pares de cores principais avaliados, as menores razões de contraste textual foram 5,67:1 no tema claro e 7,83:1 no escuro.

## Limitações e pontos para decisão humana

- A integração de carteira foi exercitada com provedor simulado. A evidência de assinatura por duas carteiras, a confirmação em Sepolia e a observação com voluntários dependem de uma rodada com deployment de teste.
- O recibo minerado informa o status. Para explicar uma reversão, a interface tenta repetir a chamada no bloco minerado. A resposta depende do provedor e do estado consultável nesse bloco. Quando falta dado decodificável, a interface mostra uma orientação genérica.
- O histórico de lastro consulta o oráculo vigente e o endereço de oráculo configurado em janelas de até 2.000 blocos. O alcance e a rapidez dependem do provedor. Uma decisão de implantação é se o histórico precisa de indexação e registro de oráculos substituídos.
- As operações demonstradas ficam em memória na tela. Para a entrega pública, decidir se o último preço liquidado é referência suficiente ou se a comparação deve receber uma fonte de cotação primária.
- O Twin mantém o objetivo e a grade do experimento publicado. Uma rodada experimental pode decidir se avalia outro objetivo e estende a grade antes de tirar conclusões econômicas.
