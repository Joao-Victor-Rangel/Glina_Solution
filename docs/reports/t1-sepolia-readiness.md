# T1: prontidão Sepolia (USD/GBP, mercado, lastro e manifesto)

Branch `feat/p0-sepolia-readiness`, base `origin/main` em `3d703bc`. Fecha as lacunas G1 e G2 da
auditoria P0 (`docs/reports/auditoria-p0-2026-11-28.md` no branch `audit/p0-readiness`). Nenhuma transação foi
enviada fora da rede local. `contracts/src` não foi alterado.

## O que mudou

| Lacuna | Mudança | Arquivos |
|---|---|---|
| G1: deploy só com BRL e EUR | O módulo Ignition implanta BRL, EUR, USD e GBP, cada um com oráculo, cobertura mínima e política própria (`usdPolicy`, `gbpPolicy`). O mercado lista EUR, USD e GBP; BRL é o meio de pagamento. `check-deployment` confere bytecode, oráculo, código da moeda, papéis e listagem das quatro moedas. | `ignition/modules/GlinaNexus.ts`, `ignition/parameters/sepolia.example.json`, `scripts/lib/{check-deployment,deployment,deployment-parameters}.ts`, `.env.example` |
| G2: sem demonstração de mercado e lastro | `scripts/demo-market.ts` executa credenciais, atestações EIP-712, emissão, oferta, proposta, aceite com três pernas e conferência de saldos, déficit de reserva com emissão revertida minerada e restauração. Rede local por padrão; Sepolia com `--confirm-sepolia`, terminal interativo, rede `sepoliaDemo` e aprovação de cada envio. | `scripts/demo-market.ts`, `hardhat.config.ts`, `scripts/lib/network-gate.ts` |
| G2: sem manifesto | `scripts/manifest.ts` confere o deployment e grava endereços, codehashes, papéis, políticas, tarifa e commit. Com `--confirm-sepolia --web` grava também `apps/web/src/data/deployment-t1.json` (formato `{chainId, addresses}` validado pela build da web da T2). `--web` é recusado fora da Sepolia. | `scripts/manifest.ts` |

A CI passa a rodar `demo-market.ts` e `manifest.ts` na rede local. Os arquivos
`contracts/deployments/local-*.json` ficam fora do Git.

## Verificação local (rede EDR 31337)

| Comando (em `contracts/`) | Resultado |
|---|---|
| `npm run build` | 18 fontes compiladas (solc 0.8.28) |
| `node scripts/check-deploy.ts` | Check OK, 8 contratos, mercado BRL com EUR/USD/GBP listados |
| `node scripts/demo-market.ts` (EUR, USD e GBP) | 15 transações por ativo; bruto 58.500, tarifa 585; déficit com `reason=15` (`INSUFFICIENT_COVERAGE`) e emissão `reverted`; restauração libera a emissão |
| `node scripts/manifest.ts` | 8 contratos conferidos; `--web` local recusado |
| `node scripts/smoke-sepolia.ts` | R02 local: sucesso e falha mineradas |
| `npx hardhat test solidity` | 194 passing |

Gas medido na demonstração EUR: proposta 230.582, aceite 294.616, atestação 67.470 a 98.979,
emissão 112.071, emissão bloqueada 65.742.

## Custo do deploy

Com quatro moedas o ensaio local usa **83 transações e 21.085.590 gas** (antes: 55 e 14.976.386).
A 20 gwei seriam cerca de 0,42 SepoliaETH, dentro do saldo informado de 1,465. O preço real deve
ser conferido no momento do deploy.

## Revisão do Codex e correções

O Codex revisou `67a7ab9` (`docs/reviews/review-t1-codex.md`: 2 bloqueadores para Sepolia, 5
correções antes da entrega, 2 observações). Os hashes locais de transação citados no parecer
foram encurtados para passar na varredura de segredos. A rodada de correção do Codex foi
interrompida por falta de crédito; ele só tinha aplicado a normalização de endereços e o
módulo de bytecode, e o Claude terminou as correções. Detalhes em [fix-t1.md](fix-t1.md).

## O que depende do usuário

1. Criar as carteiras do deployer, dos oito papéis e das partes fictícias (smoke e demonstração)
   e colocar as chaves no keystore do Hardhat. Nenhum agente recebe chave ou seed.
2. Preencher `ignition/parameters/sepolia.local.json` a partir do exemplo (carência zero em BRL e
   no ativo da demonstração).
3. Autorizar e aprovar, transação a transação, o deploy, o smoke R02, a demonstração e o
   manifesto. O roteiro está em `docs/integracao-servicos.md`, passos 3 e 4.

## Limites

- A demonstração e o manifesto em Sepolia não foram executados; o caminho remoto (rede
  `sepoliaDemo`, chaves do keystore, assinatura EIP-712 pela conta do atestador) não foi exercitado.
  O caminho local usa o mesmo código de envio e conferência.
- O manifesto web continua vazio até o deployment autorizado.
- Uma execução remota interrompida deixa o JSON parcial; arquive-o antes de repetir.
