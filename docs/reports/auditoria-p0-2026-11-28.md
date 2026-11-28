# Auditoria de prontidão P0 — 28/11/2026

Supervisor: Claude Code (sessão principal). Revisor independente previsto: Codex CLI, **indisponível** nesta rodada (limite de uso até 15:37; ver Impedimentos). Esta auditoria ainda não foi revisada por outro agente.

## 1. Referência

| Item | Valor |
|---|---|
| Commit auditado | `4ef65d1451611535829b5b8cd2f837bfb1a8f41c` (`origin/main`) |
| CI no commit | verde (secrets, contracts, python economics, python api, web) |
| PRs abertos | nenhum (#1 e #2 fechados) |
| Branches `feat/*` | 11 branches locais, todas já contidas na `main` |
| Worktree da auditoria | `~/.openclaw/glina-audit`, branch `audit/p0-readiness` |
| Ambiente | Windows 11, Node 24.18.0, Python 3.11 (venvs da rodada FIX-1), Hardhat 3.23.0, solc 0.8.28 |

## 2. Reexecução das suítes (comandos do README, saídas reais)

| Comando | Resultado | Tempo |
|---|---|---|
| `npx hardhat test solidity` | 189 passing (fuzz 1000, invariantes 64) | 41 s |
| `npx hardhat test solidity --test-profile deep` | 189 passing (fuzz 10.000 com semente fixa, invariantes 256) | 30 s |
| `npm run gas` | 189 passing; `docs/reports/gas.md` regenerado, 110 linhas de medição idênticas ao relatório anterior (só o commit de referência mudou de `290ddae` para o atual) | 5 s |
| `npx hardhat ignition deploy ignition/modules/GlinaNexus.ts` | 6 contratos na rede local | 60 s |
| `node scripts/check-deploy.ts` | "Check OK, 6 contratos, raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1, mercado BRL/EUR sem credencial e sem saldo" | 18 s |
| `node scripts/smoke-sepolia.ts` (local, chain 31337) | sucesso minerado no bloco 59 (81.496 gas); falha minerada no bloco 60, `status=reverted` (43.498 gas), após `canTransfer` retornar `reason=3` | 16 s |
| `pytest` em `economics` | 142 passed | 43 s |
| `pytest verification/z3` | 918 passed | 29 s |
| `pytest` em `apps/api` | 61 passed (1 aviso de depreciação do `starlette.testclient`) | 14 s |
| web: `npm ci`, `typecheck`, `npm test`, `npm run build` | 47 passed; build estático ok | 3,6 min |
| `node scripts/check-secrets.mjs` | 244 arquivos, 0 linhas suspeitas | 1 s |

Custo de implantação medido (rede local, módulo atual com BRL e EUR): **55 transações, 14.976.386 gas**. Preço de gás Sepolia consultado em `ethereum-sepolia-rpc.publicnode.com` nesta data: 18 wei. Mesmo a 20 gwei o custo seria cerca de 0,30 SepoliaETH (saldo informado: 1,465).

## 3. FIX-1 e itens de risco da seção 3.2 do plano

Conferência feita no código de `4ef65d1`, não nos registros.

| Item | Implementação encontrada | Mitigação | Risco residual |
|---|---|---|---|
| Admissão de token adversário | `SecondaryMarket` compara `codehash` com `keccak256(type(TokenizedCurrency).runtimeCode)`, confere `currencyCode` e o `codehash` do `IdentityRegistry` | Só o bytecode exato desta compilação entra | Mudança de compilador exige reimplantar o mercado (documentado no README) |
| Termos e políticas na proposta | `ProposalCommitments` (destinatário da tarifa, versão e hash da política dos dois tokens) validado em `submitProposal`; `termsHash` inclui `policyHash`; aceite revalida versão e hash | Mudança de política entre proposta e aceite reverte | — |
| Teto efetivo de tarifa | `fee = ceil(gross·bps/10.000)` e `fee·10.000 > gross·200` reverte com `EffectiveFeeTooHigh` | Teto de 2% exato em centavos | Brutos abaixo de 50 centavos não negociam com tarifa positiva (documentado) |
| Rollback em falha tardia | Efeitos antes das interações; três pernas com `safeTransferFrom` e conferência do delta real (`LegNotDelivered`); `nonReentrant` | Qualquer perna que falhe reverte tudo; `testFuzz_RollbackAfterPaymentTokenFailure` passou com 10.000 execuções | — |
| Recredenciamento com allowance antiga | `allowance` retorna 0 se a geração de credencial mudou (`_allowanceGenerations`) | Revogação e reemissão invalidam aprovações anteriores | — |
| Perda do último admin | `AccessControl` simples: `renounceRole` do último `DEFAULT_ADMIN_ROLE` é permitido | `check-deploy` confere a raiz; ADR 0002 manda usar multisig externo | **Médio (governança):** o contrato não impede o congelamento. Mitigação processual, não de código |
| Fronteira de confiança do oráculo | EIP-712 com domínio por cadeia e contrato; `ATTESTOR_ROLE`; sequência estritamente crescente com salto máximo; `issuedAt` monótono; validade máxima; `revokeAttestation` de emergência | Déficit é registrado, nunca rejeitado; emissão bloqueia | Um único atestador assina para todas as moedas; o admin raiz pode trocar o oráculo (âncora de confiança declarada) |
| Segregação de reservas | Registro por endereço de token; `a.token` está na mensagem assinada; `minCoverageBps` em [1,0; 3,0] | Sem reuso de atestação entre moedas | Reserva é declarada pelo custodiante fictício (não há prova de existência) |

Nenhuma vulnerabilidade crítica ou alta explorável foi encontrada nesta leitura. A leitura não substitui a revisão independente pendente.

## 4. Scripts de implantação

Confirmado em `deploy-sepolia.ts`, `deployment-parameters.ts`, `network-gate.ts` e no módulo Ignition:

- Sepolia exige `--confirm-sepolia`, terminal interativo, chain ID 11155111 e parâmetros em arquivo revisado (`GLINA_DEPLOY_PARAMETERS`).
- Os oito papéis precisam ser carteiras distintas, diferentes das contas públicas de simulação e do deployer.
- Chaves só pelo keystore do Hardhat; variáveis de ambiente com chave são recusadas.
- Inteiros validados com limites (`feeBps` ≤ 200, cobertura em [10.000; 30.000], carência ≤ 730 dias).
- O bootstrap transfere todos os papéis e renuncia aos seus, incluindo o admin.

## 5. Discrepâncias e lacunas

| ID | Discrepância | Impacto | Ação |
|---|---|---|---|
| G1 | O módulo Ignition implanta só **BRL e EUR**. O SPEC (linhas 10, 115 e 192) exige USD, EUR e GBP, e a web espera os quatro endereços | Bloqueia R02 completo e a demonstração pública do mercado | T1: incluir USD e GBP no módulo, parâmetros, `check-deployment` e exemplo |
| G2 | O smoke Sepolia cobre só R02 (transferência permitida e falha minerada). Não há script para oferta, proposta, aceite, atestação, déficit nem manifesto de implantação | Plano seção 4 não atendida | T1: script de demonstração de mercado e lastro, ensaiado em 31337, e gerador de manifesto |
| G3 | `docs/reports/gas.md` na `main` cita o commit `290ddae` | Rastreabilidade (números iguais) | Regenerado nesta branch |
| G4 | Cenário C do Digital Twin escolhe tarifa de 12%, acima do teto de 2% dos contratos | Resultado não implantável apresentado ao lado dos implantáveis | T3: classificar C como contrafactual e criar D/E com o teto real |
| G5 | A web não chama a API (usa catálogo JSON exportado). Não há CORS configurado na API | Sem impacto hoje; CORS só é necessário se a web passar a chamar a API | T2: decidir e documentar |
| G6 | Não há configuração Vercel versionada nem smoke público da API | R11 | T2 |

## 6. Checklist go/no-go

| Gate | Estado |
|---|---|
| CI verde no commit candidato | GO |
| Suítes completas e perfil profundo reexecutados | GO |
| Vulnerabilidade crítica ou alta explorável aberta | nenhuma encontrada (revisão independente pendente) |
| Ensaio local de deploy, conferência de papéis e R02 em 31337 | GO |
| Custo estimado dentro do saldo | GO (≈ 15 M gas no módulo atual) |
| Moedas exigidas pelo SPEC no deploy | **NO-GO** (G1) |
| Fluxo de mercado e lastro demonstrável em testnet | **NO-GO** (G2) |
| Carteiras dos papéis e chaves no keystore, sob controle humano | pendente do usuário |
| Autorização explícita para Sepolia | pendente do usuário |

**Decisão:** Sepolia fica **bloqueado** até G1 e G2 estarem implementados, revisados e ensaiados em 31337. O preview da Vercel em modo demonstração não depende de G1/G2 e pode ser feito após autorização.

## 7. Impedimentos

- **Codex CLI:** "You've hit your usage limit ... try again at 3:37 PM" (teste de uma palavra às 14:07). Enquanto isso, Claude implementa e o Codex revisa ao voltar. Nenhuma tarefa será integrada sem a revisão do outro agente.
- **Certora Prover:** acesso gratuito não confirmado; nenhuma submissão será feita.

## 8. Distribuição de tarefas

Cada tarefa tem worktree e branch próprios sob `~/.openclaw`. Arquivos compartilhados (`README.md`, `docs/task-matrix.md`, `docs/review-log.md`) só são editados pelo supervisor na integração; cada tarefa entrega seu relatório em `docs/reports/`.

| Tarefa | Prioridade | Implementa | Revisa | Branch | Arquivos | Depende de |
|---|---|---|---|---|---|---|
| T1 — USD/GBP no deploy, demonstração de mercado e lastro, manifesto | P0 | Claude (sessão principal) | Codex | `feat/p0-sepolia-readiness` | `contracts/ignition`, `contracts/scripts`, `contracts/test` | — |
| T2 — Prontidão Vercel e Railway sem deploy | P0 | Claude (sessão paralela) | Codex | `feat/p0-public-infra` | `apps/web` (config), `apps/api`, `.env.example`, `docs/integracao-servicos.md` | — |
| T3 — Digital Twin com teto real e fronteira de Pareto | P1 | Claude (sessão paralela) | Codex | `feat/p1-twin-pareto` | `economics/`, `research/` | — |
| T4 — Matriz de evidências formais e mutantes | P1 | Claude (sessão paralela) | Codex | `feat/p1-formal-matrix` | `verification/`, `docs/verificacao-formal.md` | — |
| T5 — Agente de IA do produto | P1 | adiado | — | — | — | T1, T2 estáveis |
| T6 — UX com voluntários, vídeo, docs finais | P2 | humano + supervisor | — | — | — | T1–T4 |

## 9. Autorizações humanas necessárias

1. Sepolia (R02 e fluxo de mercado): carteiras dos oito papéis e do deployer criadas pelo usuário; chaves inseridas por ele no keystore do Hardhat; aprovação explícita da execução. Nenhum agente recebe seed phrase ou chave.
2. Vercel: preview do modo demonstração; depois produção com os endereços Sepolia.
3. Railway: implantação da API (consome o crédito de US$ 5).
4. Merge na `main` de cada tarefa revisada.
5. Certora: confirmação de acesso gratuito antes de qualquer submissão.
