# Registro de revisoes (Claude implementa, Codex revisa)

Cada rodada: quem implementou, quem revisou, o que foi apontado, o que mudou, evidencia.

## Rodada R01-1 — 28/11/2026

- Implementacao: Claude (commit `R01` em `feat/r01-guards`).
- Revisao adversarial: Codex CLI 0.172.0, `codex exec -s read-only` (sem permissao de escrita). Prompt: `docs/reviews/prompt-r01.md`. Parecer integral: `docs/reviews/codex-r01.md`.
- Codex nao executou testes; os achados foram deduzidos do codigo, com contraexemplos.

| # | Severidade | Achado do Codex | Decisao | Mudanca | Teste |
|---|---|---|---|---|---|
| 1 | media | `issue(x, 0)` prorrogava a carencia de todo o saldo | aceito | emissao zero rejeitada (`ZERO_ISSUE` / `ZeroIssue`) | `test_RevertWhen_ZeroIssue_LockUnchanged` |
| 2 | media | `canTransfer` dava OK com `from = 0` e ignorava allowance do operador | aceito | `INVALID_ADDRESS`; novo `canTransferFrom(spender, ...)` com `INSUFFICIENT_ALLOWANCE` | `test_InvalidAddressReason`, `test_CanTransferFrom_AllowanceExactAndInfinite`, `testFuzz_CanTransferFromMatchesExecution` |
| 3 | baixa | `canIssue` dava OK antes de overflow ou revertia com `Panic` | aceito | checagem de folga do supply (`SUPPLY_LIMIT`) e comparacao do teto sem soma | `test_SupplyLimit_NoPanic`, `test_CapComparison_ExactAndAbove` |
| 4 | baixa | invariantes usavam o proprio contrato como oraculo e aceitavam "tudo reverte" | aceito | modelo fantasma independente de travas e supply; divergencia contada nos dois sentidos; pausa no handler | `invariant_LockMatchesModel`, `invariant_SupplyMatchesNetIssuance`, `invariant_NoWrongRejection` |
| 5 | baixa | cobertura de `transferFrom`, teto reduzido, permissoes e eventos menor que o anunciado | aceito | testes dirigidos novos | `test_TransferFrom_LockupCapPauseExpiryAllowance`, `test_LoweringCap_BlocksEntryOnly`, `test_RevertWhen_NonRoleCallsAdminFunctions`, `test_SeparatedRoles`, `test_Events` |

Decisoes discutiveis levantadas pelo Codex:
- Valor zero barrado pelo teto: **aceito**, teto so se aplica quando algo entra (alinha com o ADR 0001).
- `Redeemed` sem operador: **aceito**, evento agora inclui `operator`.
- Resgate administrativo durante pausa e sem consentimento: **mantido** (saida controlada de carteira revogada); risco documentado no ADR. Separacao de papeis no deploy fica para R07/R02.
- Trava unica com maior prazo em emissoes sucessivas: **mantido** (conservador, documentado); lotes por emissao ficam como extensao.
- Teto por endereco, nao por pessoa: **mantido**; hipotese operacional de uma carteira por investidor (SPEC 3.3).

Resultado apos correcoes (R01-1): `npx hardhat test solidity` → 41 passing (unitarios, 2 fuzz com 1000 execucoes cada, 6 invariantes com 64 sequencias de profundidade 50). Hardhat 3.23.0, solc 0.8.28, OpenZeppelin 5.6.1.

## Rodada R10-1 — 28/11/2026

- Implementacao: agente Claude (subagente) na branch `feat/r10-reserve`, commits `904e47f` e `b9cb7dd`. Integrado em `feat/r01-guards` por merge.
- Revisao adversarial: Codex CLI 0.172.0, somente leitura. Detalhes: `docs/reviews/round-r10.md`, parecer `docs/reviews/codex-r10.md`.
- Achados aceitos: marca de resgate futura aceita e depois liberava a reserva cheia (media); sequencia `uint64` maxima travava a moeda para sempre (media); `coverageOf` divergia da visao do token antes da primeira atestacao (baixa); lacunas de teste em vetores de 512 bits, campos assinados e ordem snapshot/resgate (baixa).
- Mantidos e documentados: revogacao do atestador nao invalida assinaturas pendentes; atestacao retida pode ser publicada ate a proxima; eventos de incidente so na submissao; confianca concentrada no custodiante e no admin; frontrunning de atestacao de deficit no mesmo bloco.
- Verificacao pelo Claude principal: `npx hardhat test solidity` rodado de novo no worktree e apos o merge → 79 passing.

## Rodada R03-1 — 28/11/2026

- Implementacao: agente Claude (subagente) na branch `feat/r03-market`, commits `85a9302` e `944ae9d`. Detalhes: `docs/reviews/round-r03.md`, parecer `docs/reviews/codex-r03.md`.
- Achados do Codex, todos aceitos: token listado que "mente" sobre a transferencia (alta, so se o admin listar token ruim) → regras de listagem e checagem do delta real de cada perna; destinatario da tarifa mudava entre proposta e aceite (media) → congelado na proposta; preview dava OK e o token revertia quando o vendedor era o destinatario da tarifa (media) → tesouraria nao pode ser parte; versao de politica fora do compromisso (media) → versoes congeladas na proposta; cancelamento so por id apos reorg (baixa) → exige hash; mercado como destinatario da tarifa (baixa) → proibido.
- Mantidos e documentados: tarifa vigente no aceite, limitada por `maxFee`; allowance compartilhada entre propostas; teto de 2% nominal (1 centavo minimo); `previewSettlement` cobre so as tres transferencias; ordens EIP-712 assinadas ficam como extensao.
- Integracao com R10 (Claude principal): o BRL de teste e as moedas de teste do mercado passaram a ser ligados ao oraculo de lastro antes de emitir (`MarketBase._deployBrl`, `Market.t.sol`). Sem isso, 2 `setUp` e 3 testes falhavam com `ReserveNotConfigured`, que e o comportamento correto do R10.
- Verificacao: 94 passing no worktree; apos merge e integracao → 132 passing.

## Rodada R04 — 28/11/2026

- Implementacao: agente Claude (subagente) na branch `feat/r04-pricing`; pacote Python `economics/glina_econ` (Decimal, Nash em forma fechada, casamento por LP/MILP). Integrado em `feat/r01-guards`. Detalhes: `docs/reviews/round-r04.md`, parecer `docs/reviews/codex-r04.md`.
- Achados do Codex (10, todos aceitos): arredondamento do otimo de Nash quebrava o ganho estrito (alta) → liquidacao na malha de centavos; excedente total misturava contrafactuais (alta) → reservas efetivas B*/V*; LP gerava fluxos fora do MVP (alta) → saldo e teto por carteira, modo MVP inteiro; objetivo chamava sobra dos usuarios de excedente total (media); `taxa_min` negativa, pesos extremos, margem primaria negativa, memoria com preco truncado, aresta de excedente zero (media); testes fracos (baixa).
- Divergencias para decisao humana: ganho estrito vs. `U_i >= d_i` da SPEC 6.3; duas convencoes de atribuicao do desagio (mesmo liquido, componentes diferentes).
- Fica para R09: escolha da tarifa (`select_fee`) e simulador.
- Verificacao pelo Claude principal: `economics\.venv\Scripts\python -m pytest` rodado de novo no worktree → 129 passed.

## Rodada Codex-build-1 (R05, R08, R09) — 28/11/2026

Papeis invertidos: o Codex CLI 0.172.0 implementou (`codex exec -s workspace-write`, sem rede, sem commit) a partir de `docs/codex-tasks/build-rXX.md`; o Claude revisou e reexecutou tudo antes de commitar.

- R08 gas (`feat/r08-gas`): sem mudanca em `contracts/src`. Metodologia por `gasleft()` em volta de CALL, baseline ERC20 OZ puro. Revisao: medicao justa (estado preparado fora do intervalo, contratos distintos, temperatura de acesso explicada). Reexecucao: 176 passing; `npm run gas` regenera o relatorio. Maior sobrecusto: emissao da moeda com lastro para carteira zerada (+84.169 gas, +258,56%).
- R05 explicacoes e API (`feat/r05-explain-api`): catalogo completo, privacidade respeitada (explicacoes sobre a contraparte nao expoem prazo, grupo nem motivo dela). Reexecucao: 60 passed.
- R09 Digital Twin (`feat/r09-twin`): reexecucao 142 passed; a rodada padrao (145 s) reproduziu os 5 CSV byte a byte.
  - Resultado (sintetico): a tarifa que maximiza a margem na calibracao (12%, teto da grade) elimina o P2P e C reproduz A; B (1%) perde R$ 2.377 de margem por trajetoria e ganha R$ 3.130 de utilidade dos usuarios.
  - Pontos de revisao para decisao humana: (1) o objetivo de C e so a margem da instituicao no horizonte simulado, sem valor de vida do cliente novo, o que favorece suprimir o P2P; (2) a grade para em 12%, que e a solucao de canto; (3) uma variante de C com objetivo de bem-estar ou restricao de volume minimo P2P mudaria a conclusao. Nada foi forcado a favor de C.
- Observacao de ambiente (rodada anterior): o sandbox do Codex deixou `%TEMP%\pytest-of-<usuario>` com ACL restrita; rodar pytest com `--basetemp` proprio evita o erro de permissao (nao e defeito do codigo).

## Auditoria de seguranca SEC-1 (Codex, somente leitura) — 28/11/2026

- Prompt: `docs/reviews/prompt-security-audit.md`; parecer: `docs/reviews/codex-security-audit.md` (commit auditado `e6bcd6e`; Codex reexecutou 176 testes).
- Triagem do Claude (contraexemplos conferidos contra o codigo):

| Sev. | Achado | Decisao | Encaminhamento |
|---|---|---|---|
| Alta | Mercado confia no `balanceOf` do proprio token para provar a entrega; token adversarial listado (ou BRL adversarial no construtor) falsifica os deltas | aceito (pressupoe admin listar token ruim, mas o mercado nao deve depender disso) | correcao: aceitar so tokens do projeto (lista imutavel no deploy ou codehash esperado + mesmo `IdentityRegistry`), checagem no deploy |
| Media | Tesouraria e versoes de politica escolhidas na inclusao da proposta, nao no que o comprador viu | aceito | correcao: comprador passa tesouraria e compromissos de politica esperados no calldata de `submitProposal`; reverte se mudou |
| Media | Recredenciar o mesmo endereco reativa allowances antigas | aceito como risco operacional | procedimento: recuperacao migra para endereco novo; avaliar "geracao de credencial" no token |
| Media | Renuncia do ultimo admin raiz congela a rotacao de papeis | aceito como risco de governanca | deploy com multisig/transferencia em duas etapas; `check-deploy` verifica a matriz de papeis |
| Media (suspeita) | Marca de resgate x pagamento pendente; duas moedas iguais sobre a mesma reserva | dependem do servico de atestacao | documentar o procedimento do atestador (fotografia apos liquidacao; reserva segregada por contrato) |
| Baixa | Mesma versao de politica com parametros diferentes sob reorg | aceito | correcao: incluir hash do conteudo da politica no `termsHash` |
| Baixa | Mercado pode receber saldo por transferencia direta se credenciado | aceito | `check-deploy` garante mercado sem credencial; opcional bloquear no token |
| Info | Contador cumulativo de resgates no limite de uint256 | mantido | dominio de negocio limitado; documentado |

- As correcoes de contrato ficam para a rodada FIX-1 (pendente), depois de integrar deploy/CI e verificacao formal (que modelam o codigo atual).

## Rodadas Codex-build-2, FORMAL-1, CVL-1 e CVL-2 — 28/11/2026

- R05 web (`feat/r05-web`): Codex implementou; Claude reexecutou typecheck, 47 testes vitest, `next build`, 61 testes da API e testou no navegador o bloqueio com explicacao antes da assinatura. Corrigido rotulo sem acento.
- Infra (`feat/infra-deploy-ci`): plano de integracao, `.env.example`, Ignition, smoke R02 local (sucesso e revert minerado na chain 31337), check de papeis, CI/nightly/deploy manual, Railway. Nada implantado; Sepolia so com `--confirm-sepolia` e chaves no keystore.
- FORMAL-1 (`feat/formal-verification`): modelo Z3 indutivo (812 checagens: provas por `unsat` da negacao, nao vacuidade e mutacoes por `sat`), perfil de fuzz `deep` (10.000 execucoes, 256x100), 180 testes Solidity. Achado baixo: tarifa minima de 1 centavo = 100% de um bruto de 1 centavo.
- CVL-1: specs Certora dos 5 contratos; 11/11 confs compilam e tipam localmente (`--compilation_steps_only`), nada enviado a nuvem.
- Revisao cruzada: Claude (`docs/reviews/claude-certora-review.md`, C1-C6) e sessao independente do Codex (`docs/reviews/codex-certora-crossreview.md`, 18 itens; varios altos: rollback sem falha tardia, debito de allowance, separacao de papeis, pre-estado espurio, pausa/expiracao/cancelamento sem referencia).
- CVL-2: 18 de 24 itens incorporados, 6 parciais (dependem do Prover ou da FIX-1); 14/14 confs compilam localmente (6 cenas, 8 variantes de cobertura). A primeira sessao foi interrompida pelo filtro automatico de ciberseguranca da OpenAI; retomada com redacao neutra a partir do estado parcial.
- Status honesto: nenhuma regra CVL foi verificada pelo Prover (acesso Certora pendente e possivel custo). Rotulo maximo: `compila-local`.
- Integracao: conflitos em `.gitignore` e `hardhat.config.ts` resolvidos (perfis `default`/`deep`; nightly usa `--test-profile deep`). Varredura de segredos ganhou lista explicita de constantes publicas (sementes, slot ERC-7201, topico de evento).
