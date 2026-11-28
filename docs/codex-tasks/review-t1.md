# Revisão independente para o Codex: T1, prontidão Sepolia (USD/GBP, mercado, lastro, manifesto)

Você é o REVISOR desta rodada. O Claude implementou no branch `feat/p0-sepolia-readiness`
(worktree atual, base `origin/main` em `3d703bc`). A tarefa é somente leitura: confira se o
deploy, a demonstração e o manifesto fazem o que o relatório diz e se o caminho Sepolia continua
controlado pelo operador. Use linguagem neutra e descritiva.

## Regras

- Não altere arquivos rastreados. Sem `git commit`, `git push`, `git checkout` de outro branch,
  `git stash` ou `git merge`.
- Sem rede, sem Sepolia, sem RPC externo, sem chaves. Não defina `CONFIRM_DEPLOY=yes` e não use
  `--confirm-sepolia`. Tudo roda na rede EDR em processo (chain 31337).
- Não altere `contracts/src`.
- Saídas temporárias só em `contracts/deployments/local-*.json` (ignorados) ou em `%TEMP%`.

## Leia

- `docs/reports/t1-sepolia-readiness.md` (relatório do implementador).
- `contracts/ignition/modules/GlinaNexus.ts`, `contracts/ignition/parameters/sepolia.example.json`.
- `contracts/scripts/lib/{check-deployment,deployment,deployment-parameters,network-gate}.ts`,
  `contracts/hardhat.config.ts`.
- `contracts/scripts/demo-market.ts`, `contracts/scripts/manifest.ts`,
  `contracts/scripts/smoke-sepolia.ts`, `contracts/scripts/deploy-sepolia.ts`.
- `apps/web/src/deployment-config.ts` e `apps/web/scripts/check-public-config.mjs` (consumidores
  do manifesto web).
- `.env.example`, `.github/workflows/ci.yml`, `docs/integracao-servicos.md` (passos 3 e 4).
- Para conferir a correspondência: `contracts/src/SecondaryMarket.sol`, `ReserveOracle.sol`,
  `TokenizedCurrency.sol`, `CompliantToken.sol`.

## Execute (em `contracts/`, PowerShell) e cole a saída real

```powershell
npm run build
node scripts/check-deploy.ts
node scripts/demo-market.ts
node scripts/demo-market.ts --asset=USD
node scripts/demo-market.ts --asset=GBP
node scripts/manifest.ts
node scripts/manifest.ts --web          # deve falhar fora da Sepolia
node scripts/smoke-sepolia.ts
npx hardhat test solidity
```

Na raiz: `node scripts/check-secrets.mjs`. Na web (`apps/web`): `npx vitest run` para confirmar que
o manifesto vazio continua aceito.

## Pontos a verificar

1. **Deploy com quatro moedas.** O módulo implanta BRL, EUR, USD e GBP com código de moeda
   correto, política própria, oráculo e cobertura mínima, e lista só EUR, USD e GBP no mercado?
   Os ids Ignition são estáveis e sem colisão? Algum papel ou configuração ficou com o deployer?
2. **check-deployment.** Cobre as quatro moedas em todas as checagens (bytecode, oráculo, código,
   papéis, política, saldo e credencial do mercado, listagem)? Há checagem que ficou só em EUR?
3. **Demonstração.** Cada etapa corresponde às regras do contrato (grupo aceito pelas duas
   políticas, credencial da tesouraria, atestação EIP-712 com domínio e tipos corretos, sequência e
   `issuedAt` monótonos, reserva mínima arredondada para cima, `maxFee`, compromissos da proposta)?
   As asserções de saldo e eventos realmente detectariam uma liquidação errada? O déficit usa
   `reason=15` e a emissão bloqueada fica minerada como `reverted` sem alterar a oferta?
4. **Caminho Sepolia.** Sem `--confirm-sepolia` nada sai da rede local? Com ele, o script exige
   terminal interativo, carteiras dedicadas (não privilegiadas, não públicas de simulação), passa
   pelo `network-gate` (aprovação por envio, recusa de chave em variável de ambiente para as novas
   chaves) e recusa sobrescrever evidência anterior? A assinatura EIP-712 do atestador pode ocorrer
   sem aprovação explícita do operador? Diga se isso é aceitável e o que mudaria.
5. **Manifesto.** O manifesto só é gravado após `checkDeployment`? O manifesto web segue o
   formato que `deployment-config.ts` aceita (chaves, chain ID, endereços distintos)? `--web` é
   recusado fora da Sepolia? O campo `source.dirty` reflete o estado certo?
6. **CI, configuração e docs.** O CI roda os novos scripts sem segredo? `.env.example`, README,
   `docs/integracao-servicos.md` e o relatório estão coerentes com o código (números de
   transações, gas, custo estimado, nomes de variáveis)?

## Entrega

Grave `docs/reviews/review-t1-codex.md` (arquivo não rastreado, sem commit) com: commit revisado,
comandos executados e saídas reais; achados numerados com arquivo:linha, severidade (bloqueia Sepolia
/ corrigir antes da entrega / observação), cenário concreto e correção sugerida (sem aplicar); o que
não pôde ser verificado e por quê. Repita o resumo na mensagem final, com a contagem por severidade.

O Python e o Node do sandbox podem diferir do ambiente do operador; registre qualquer contorno.
