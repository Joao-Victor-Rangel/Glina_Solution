# Tarefa de implementação para o Codex: correções da revisão T1 (prontidão Sepolia)

Você é o IMPLEMENTADOR desta rodada. Corrija, no branch `feat/p0-sepolia-readiness` (worktree
atual), os 9 achados de `docs/reviews/review-t1-codex.md` (sua própria revisão do commit
`67a7ab9`). O Claude vai revisar, rodar de novo e fazer o commit depois. Use linguagem neutra.

## Regras

- Não rode `git commit`, `git push`, `git checkout` de outro branch, `git stash` nem `git merge`.
- Sem rede, sem Sepolia, sem RPC externo, sem chaves. Não defina `CONFIRM_DEPLOY=yes` e não use
  `--confirm-sepolia`. Tudo roda na rede EDR em processo.
- Não altere `contracts/src`. Testes novos são permitidos.
- Saídas temporárias só em `contracts/deployments/local-*.json` (ignorados) ou em `%TEMP%`.

## O que fazer

1. **Bloqueador 1 (separação do deployer):** normalize os endereços (`getAddress`/`isAddressEqual`)
   em `assertSeparateDeployer`, na unicidade dos papéis e em toda comparação de carteiras dos
   scripts (deploy, smoke, demo, manifesto). Acrescente um teste que reproduza a falha (mesma
   carteira em minúsculas e em checksum) e passe depois da correção.
2. **Bloqueador 2 (aprovação da atestação):** em Sepolia, antes de assinar o EIP-712, mostre os
   campos da atestação, o hash tipado e o efeito esperado (cobertura, déficit ou restauração) e
   exija confirmação explícita no terminal (por exemplo digitar `ASSINAR`). Localmente não pergunte.
   Atualize o roteiro em `docs/integracao-servicos.md`.
3. **Escopo da demo:** antes de qualquer escrita, valide o estado inicial em Sepolia (credencial da
   tesouraria só é emitida se ausente ou vencida, nunca substituída em outro grupo; lastro
   compartilhado só é alterado com aviso e confirmação) e documente o que a demo altera.
4. **Evidência e retomada:** trava exclusiva (como o smoke), registro do hash pendente antes de
   esperar o recibo e uma forma de retomar a restauração do lastro se a execução parar após o
   déficit (por exemplo `--stage=restore`).
5. **check-deployment:** confira o bytecode de todos os contratos implantados, o conjunto exato de
   papéis e listagens esperados, e oito endereços distintos.
6. **Manifesto:** `source.dirty` deve considerar todos os arquivos que afetam o deploy (fontes,
   Ignition, `hardhat.config.ts`, scripts e lock); fixe o bloco usado nas leituras.
7. **Asserções da demo:** valide os argumentos do evento `Settled` e registre no JSON a oferta
   total antes e depois da emissão revertida e o `canIssue` após a restauração.
8. **Observações:** registre no relatório a mudança dos ids Ignition e, no roteiro, os cinco
   signatários que precisam de saldo, a confirmação de leitura do manifesto e que os 15 envios
   pressupõem o estado inicial do ensaio.
9. Atualize `docs/reports/t1-sepolia-readiness.md`, `.env.example` e README se algo mudar.

## Verificação (rode e cole a saída real, em `contracts/`)

```powershell
npm run build
node scripts/check-deploy.ts
node scripts/demo-market.ts
node scripts/demo-market.ts --asset=USD
node scripts/demo-market.ts --asset=GBP
node scripts/manifest.ts
node scripts/manifest.ts --web
node scripts/smoke-sepolia.ts
npx hardhat test solidity
```

Mais os testes novos que você criar e, na raiz, `node scripts/check-secrets.mjs`.

## Entrega

Grave `docs/reports/fix-t1.md`: tabela achado → arquivo(s) → solução → evidência (comando e
saída); o que ficou pendente e por quê. Repita o resumo na mensagem final.
