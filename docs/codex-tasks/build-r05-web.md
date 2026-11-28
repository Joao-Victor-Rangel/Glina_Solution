# Tarefa de implementacao para o Codex: R05 interface web (Next.js + viem)

Voce e o IMPLEMENTADOR desta rodada. O Claude fara a revisao adversarial depois. Leia antes: `SPEC.md` (secoes 2, 4, 4.2, 4.3, 5, 7, 8, 9, 14), `contracts/src/*.sol`, `apps/api/` (catalogo `glina_api/explicacoes.py`, endpoints), `docs/privacidade-onchain.md`, `economics/README.md`, `research/twin-resultados.md`, `docs/reports/gas.md`, `docs/task-matrix.md`.

## Regras

- Trabalhe so dentro deste repositorio. Nao rode `git commit`, `git push`, nem altere branches. SEM REDE: dependencias ja instaladas em `apps/web/node_modules` (Next.js 16.4, React 19.3, viem 2.58, TypeScript 5.9, vitest 5, @testing-library/react, jsdom). Nao adicione pacotes. Nao use `next/font/google` nem recursos remotos (fontes, imagens, CDNs). Defina `NEXT_TELEMETRY_DISABLED=1` ao rodar o Next.
- Nao altere `contracts/src`, `economics/glina_econ` nem a logica de `apps/api/glina_api` (pode adicionar um script de exportacao em `apps/api`).
- Nao invente resultados: numeros mostrados na interface vem de arquivos gerados a partir das fontes reais (CSV do twin, catalogo, ABIs) ou da blockchain. Dados de demonstracao sao explicitamente rotulados como "Demonstracao (dados ficticios)".
- Nenhuma chave privada, seed ou segredo no codigo ou no navegador; o usuario assina com a propria carteira (MetaMask via `window.ethereum`). A IA nao faz parte do produto nesta rodada.

## Fontes de dados (geradas, nunca digitadas a mao)

1. Catalogo de explicacoes: adicione `apps/api/glina_api/exportar.py` (`python -m glina_api.exportar <saida>`) que grava JSON com motivos e erros (codigo, titulo, explicacao, acao, quem_resolve, severidade, assinatura e seletor). Grave em `apps/web/src/data/explicacoes.json`. Adicione um teste Python em `apps/api/tests/` que falha se o JSON commitado divergir da exportacao. Rode-o com `apps\api\.venv\Scripts\python -m pytest` dentro de `apps/api` (use `--basetemp` dentro do repositorio).
2. ABIs: `apps/web/scripts/export-abi.mjs` le `contracts/artifacts` (rode `npx hardhat build` em `contracts/` se precisar) e grava `apps/web/src/abi/*.json` so com o campo `abi` de `IdentityRegistry`, `RestrictedShare`, `TokenizedCurrency`, `ReserveOracle`, `SecondaryMarket`.
3. Digital Twin: `apps/web/scripts/export-twin.mjs` converte `economics/twin/out/default/{resumo,sensibilidade,estresse,calibracao}.csv` em `apps/web/src/data/twin.json`.
4. Enderecos: `apps/web/src/config.ts` le `NEXT_PUBLIC_CHAIN_ID` (padrao 11155111, Sepolia) e `NEXT_PUBLIC_*_ADDRESS` para cada contrato. Sem enderecos, a interface entra em modo Demonstracao com fixtures ficticias em `apps/web/src/data/demo.ts` e avisa isso em todas as telas. Documente as variaveis em `apps/web/.env.example`.

## Telas (SPEC 8), em portugues, App Router

- Inicio: o que e o Glina Nexus, estado da conexao (carteira, rede, modo demonstracao ou contratos configurados), links para as telas.
- Carteira: saldos de cotas e de moedas em blocos separados; credencial (habilitada, validade, sem dados civis); saldo travado e data de liberacao; formulario de transferencia com PRE-VALIDACAO (`canTransfer`/`canTransferFrom` em leitura) que mostra o motivo em portugues e a acao sugerida ANTES de assinar; recibo com hash e link para o explorador da rede. Se a transacao reverter, decodificar o erro (viem `decodeErrorResult` com as ABIs) e mostrar a explicacao do catalogo. Nunca mostrar dados da contraparte (siga a privacidade do catalogo).
- Mercado: ofertas EUR/USD/GBP, preco de referencia, proposta (preco, tarifa maxima, validade), aceite com custo total e beneficio comparativo; memoria de calculo do exemplo 6.1 (porte para TypeScript so a formula de exibicao necessaria OU leia de um JSON gerado a partir de `glina_econ`; nao duplique logica economica sem teste que compare com os numeros do `economics/tests/test_pricing.py`).
- Compliance (gestor): politica atual (teto, grupos, carencia, versao), formulario de nova politica com validacao dos limites do contrato e previa do impacto; o envio so funciona se a carteira tiver o papel (o contrato decide; a interface explica o erro). Pausa e retomada se a carteira for PAUSER.
- Lastro: posicao atestada por moeda, horario, validade, cobertura, estado de emissao (liberada / bloqueada com motivo) e historico de atestacoes por eventos.
- Digital Twin: cenarios A/B/C com as diferencas pareadas e IC de 95%, sensibilidade e estresse a partir de `twin.json`; aviso destacado de dados sinteticos; NAO apresentar C como vencedor; incluir a ressalva registrada em `docs/review-log.md` (objetivo so de margem, grade para em 12%).
- Auditoria: enderecos dos contratos e links do explorador, versoes de politica, links para `docs/reports/gas.md`, `docs/review-log.md`, `docs/privacidade-onchain.md`, limitacoes. Numeros de testes so se vierem de arquivo gerado por comando real; senao mostre os comandos para reproduzir.
- Central de explicacoes: busca no catalogo por codigo ou palavra; campo para colar revert data hex e ver a explicacao.

Criterio de UX (SPEC 8): um usuario novo consegue fazer uma negociacao ficticia e entender uma rejeicao sem ajuda. Linguagem simples, acessivel (rotulos, foco, contraste AA), responsiva (celular e desktop), sem jargao tecnico no texto principal (detalhes tecnicos em secao recolhivel). Visual sobrio e profissional, CSS proprio (CSS Modules ou um `globals.css` com variaveis), modo claro e escuro.

## Testes (vitest + testing-library)

- Decodificacao: revert data montada com viem `encodeErrorResult` para pelo menos 5 erros vira a explicacao certa; dado desconhecido vira mensagem generica.
- Pre-validacao: cada `Reason` devolvido por um cliente simulado mostra titulo e acao do catalogo e bloqueia o botao de assinar.
- Privacidade: a explicacao de `RECIPIENT_NOT_APPROVED` nao mostra dados do destinatario.
- Modo demonstracao: sem enderecos, todas as telas exibem o aviso.
- Twin: a tela mostra os numeros de `twin.json` (compare com o CSV) e o aviso de dados sinteticos.
- Renderizacao basica de cada pagina sem erro.

## Entrega

- Em `apps/web`: `npm run typecheck`, `npm test`, `npm run build` passando. Cole as saidas reais no relatorio.
- `apps/web/README.md`: como rodar (`npm run dev` na porta 3100), variaveis, modo demonstracao, como regenerar dados.
- `docs/reviews/build-r05-web.md`: arquivos, decisoes, comandos e saidas, limitacoes, pontos para decisao humana.
- Mensagem final: resumo e resultado dos tres comandos.
