# Tarefa de implementacao para o Codex: R08 eficiencia de gas

Voce e o IMPLEMENTADOR desta rodada. O Claude fara a revisao adversarial depois. Leia antes: `SPEC.md` (secoes 2.2, 10.2, 14), `contracts/src/*.sol`, `contracts/test/*.sol`, `contracts/hardhat.config.ts`, `docs/adr/0001-single-movement-point.md`.

## Regras

- Trabalhe so dentro deste repositorio. Nao rode `git commit`, `git push`, nem altere branches. Nao use rede; `contracts/node_modules` ja esta instalado (Hardhat 3.23, solc 0.8.28, OpenZeppelin 5.6.1, forge-std).
- Nao enfraqueca nenhuma guarda, invariante ou teste existente. Os 132 testes atuais devem continuar passando com `npx hardhat test solidity` (rode dentro de `contracts/`).
- Nao invente numeros: toda medida vem de comando executado, com saida real.

## O que construir

1. Baselines em `contracts/test/gas/` (ou `contracts/src/baseline/` se precisar compilar como fonte): um ERC20 OpenZeppelin puro sem guardas, para comparar com `RestrictedShare` e `TokenizedCurrency`.
2. `contracts/test/Gas.t.sol`: cenarios medidos de forma reprodutivel, cada um em estado "quente" e "frio" quando fizer diferenca (saldo destino zero vs nao zero):
   transfer, transferFrom, issue (com e sem lastro), redeem, setPolicy, credencial issue/revoke no `IdentityRegistry`, submissao de atestacao no `ReserveOracle`, `postOffer`, `submitProposal`, `acceptProposal` (liquidacao das 3 pernas) e as visoes `canTransfer`/`canTransferFrom`/`canIssue`; baseline: transfer/transferFrom/mint/burn do ERC20 puro e 3 transfers puros para comparar com a liquidacao.
   Use `gasleft()` antes/depois ou o mecanismo de snapshot do Hardhat (`npx hardhat test solidity --snapshot`, `--gas-stats`, `--gas-stats-json <arquivo>`). Explique qual numero e qual (custo de execucao interno vs custo da transacao com 21000 e calldata).
3. Script `contracts/scripts/gas-report.mjs` (Node, sem dependencias novas) que roda o necessario e gera `docs/reports/gas.md` com: versoes (Hardhat, solc, otimizador e runs, OZ), commit (`git rev-parse HEAD`, leitura permitida), comando, tabela por operacao com baseline, sobrecusto absoluto e percentual das guardas, e de onde vem o custo (leituras do registro de identidade, trava, teto, lastro).
4. Otimizacao opcional: so se houver ganho claro e seguro (ex.: cache de leitura de storage, `immutable`, ordem de checagens que nao muda o resultado). Cada mudanca em `contracts/src` deve: manter todos os testes, nao mudar nenhum `Reason` devolvido, e aparecer no relatorio com antes/depois. Se em duvida, NAO otimize; proponha no relatorio.
5. Adicione o script em `contracts/package.json` (`"gas": "node scripts/gas-report.mjs"`).

## Entrega

- Rode `npx hardhat test solidity` e o script de gas; cole as saidas reais no relatorio.
- `docs/reviews/build-r08.md`: arquivos, metodologia, tabela resumida, otimizacoes feitas ou propostas, limitacoes (ex.: gas em rede local vs Sepolia, warm/cold).
- Mensagem final: resumo, numero de testes passando e as 3 maiores sobretaxas das guardas.
