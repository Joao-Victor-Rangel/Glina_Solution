# T1: correções da revisão do Codex

Revisão: `docs/reviews/review-t1-codex.md` sobre `67a7ab9`. A rodada de correção do Codex
(`docs/codex-tasks/fix-t1.md`) parou por falta de crédito depois de aplicar a normalização de
endereços e escrever `scripts/lib/deployment-bytecode.ts`. O Claude revisou essas partes, manteve as
duas, descartou um módulo de histórico de papéis por eventos (varredura de logs com limites de
intervalo dos RPCs gratuitos) e implementou o restante. Nada foi enviado à Sepolia.

| # | Achado | Solução | Evidência |
|---|---|---|---|
| 1 | Deployer igual a um papel passava com grafias diferentes | `isAddressEqual`/`getAddress` em `assertSeparateDeployer`, unicidade dos papéis, contas de simulação (`isLocalAccount`) e comparações de carteiras em deploy, smoke e demo | `node --test test/readiness.test.ts`: 2 pass (mesma carteira em minúsculas e checksum é recusada) |
| 2 | Atestador assinava antes da confirmação | Em Sepolia, antes de cada `signTypedData` o script mostra campos, `hashAttestation` e efeito (cobertura, déficit, restauração) e exige `ASSINAR`; o plano inteiro exige `DEMONSTRAR` antes do primeiro envio | Caminho local sem perguntas; caminho remoto não exercitado (sem Sepolia) |
| 3 | Demo podia substituir a credencial da tesouraria e mexer no lastro sem aviso | Credencial vigente aceita (qualquer grupo permitido pelas duas políticas) é mantida; credencial vigente da tesouraria em grupo não aceito interrompe a execução; o plano impresso declara credenciais, emissões e a janela de déficit | Roteiro em `docs/integracao-servicos.md` |
| 4 | Evidência sobrescrita e sem retomada | Trava exclusiva `.lock`; hash gravado como `pending` antes de esperar o recibo; `--stage=restore` retoma a restauração a partir da evidência salva, conferindo o escopo | `--stage=restore` local recusado; JSON local com 15 etapas e 0 pendentes |
| 5 | Bytecode conferido só em parte | `deployment-bytecode.ts` reconstrói o bytecode esperado dos 8 contratos, preenchendo os imutáveis do oráculo (domínio EIP-712) e do mercado; oito endereços distintos; nenhum contrato do deploy além de EUR/USD/GBP listado | `check-deploy.ts`: Check OK com igualdade exata do código |
| 6 | `source.dirty` falso com `hardhat.config.ts` alterado | Verificação Git cobre `src`, `ignition/modules`, `hardhat.config.ts`, `scripts`, `package.json` e lock, incluindo não rastreados; leituras do manifesto fixadas num bloco | `manifest.ts`: `dirty=True` com a árvore de trabalho alterada |
| 7 | `Settled` só contado | Argumentos do evento conferidos (ids, partes, ativo, quantidade, preço, bruto, tarifa, destinatário); JSON registra oferta total antes e depois da emissão revertida e `canIssue` após a restauração | `supplyBefore=supplyAfter=10000`; `canIssueAfter={allowed:true, reason:0}` |
| 8 | Ids Ignition mudaram | Cinco ids de configuração mudaram em relação à `main` anterior (`<moeda>_setReserveOracle`, `<moeda>_setMinCoverage`, `market_list_<moeda>`). Um journal Sepolia iniciado com o módulo antigo não deve ser retomado com este; como nenhum deploy Sepolia existe, não há journal afetado | — |
| 9 | Roteiro incompleto | Roteiro cita os cinco signatários com saldo, a confirmação do manifesto (`dirty=false`) e que os 15 envios pressupõem o estado inicial | `docs/integracao-servicos.md`, passos 3 e 4 |

## Limite conhecido

O conjunto de detentores de cada papel é conferido contra o deployer e as oito carteiras
configuradas, não contra todas as contas possíveis: `AccessControl` não enumera membros, e a
enumeração por eventos foi deixada de fora. Uma concessão a uma carteira estranha só aparece
consultando os eventos `RoleGranted` no explorador.

## Verificação (rede local, em `contracts/`)

| Comando | Resultado |
|---|---|
| `node --test test/readiness.test.ts` | 2 pass |
| `node scripts/check-deploy.ts` | Check OK, 8 contratos, bytecode exato |
| `node scripts/demo-market.ts --asset=EUR\|USD\|GBP` | 3 × Demonstração OK, 15 etapas, 0 pendentes |
| `node scripts/manifest.ts` / `--web` | manifesto gravado / `--web` recusado fora da Sepolia |
| `node scripts/smoke-sepolia.ts` | R02 local OK |
| `npx hardhat test solidity` | 194 passing |
| `node scripts/check-secrets.mjs` (raiz) | 312 arquivos, 0 linhas suspeitas |
