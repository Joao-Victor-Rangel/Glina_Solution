# Revisao do Claude sobre a FIX-1 (codigo de contratos)

Escopo: diff de `contracts/src` (CompliantToken, IdentityRegistry, SecondaryMarket, TokenizedCurrency) e ADR 0002, no estado parcial deixado pelo Codex (a sessao parou pelo limite de uso antes de propagar e documentar). Reexecucao: `npx hardhat test solidity` → 189 passing.

## Correcoes conferidas

| SEC-1 | Mudanca | Avaliacao |
|---|---|---|
| Alta (entrega por `balanceOf` de token arbitrario) | Mercado fixa `keccak256(type(TokenizedCurrency).runtimeCode)`; BRL e ativos listados precisam ter esse codehash, o mesmo `IdentityRegistry` (codehash conferido) e 2 casas; checagem de codehash antes de qualquer chamada ao token; checagem de delta mantida | Correta. Viavel porque `identity`, `_decimals` e `currencyCode` deixaram de ser `immutable` (runtime identico entre instancias). Custo: SLOAD frio a mais por leitura de `identity` (ver relatorio de gas). Limite: so moedas `TokenizedCurrency` desta compilacao; proxy ou recompilacao exige novo mercado (registrado no ADR). |
| Media (tesouraria/politica na inclusao) | `submitProposal(..., ProposalCommitments expected)`; reverte com `FeeRecipientChanged`, `PolicyVersionChanged`, `PolicyHashChanged`; `proposalCommitments(asset)` para a interface | Correta. Os compromissos gravados sao os que o comprador viu. |
| Baixa (versao igual, parametros diferentes) | `policyHash() = keccak256(abi.encode(Policy))` no `termsHash` e revalidado no aceite | Correta. |
| Formal (tarifa efetiva 100% em 1 centavo) | `EffectiveFeeTooHigh` se `fee*10000 > gross*200`, na proposta e no aceite | Correta; efeito: com tarifa positiva, bruto < 50 centavos nao negocia (registrado no ADR). |
| Baixa (mercado recebendo saldo) | `IdentityRegistry.permanentlyExclude` (so admin raiz, so contrato, irreversivel); `isVerified` falso para excluidos; listagem exige exclusao e saldo zero | Correta. Observacao info: o admin raiz pode excluir permanentemente qualquer contrato (ex.: carteira multisig de um investidor); poder administrativo a registrar na governanca. |
| Media (recredenciamento reativa allowance) | Geracao `uint128` por carteira; revogacao incrementa; reemissao apos revogacao incrementa de novo; `allowance` devolve 0 se a geracao gravada no `approve` diverge (dono e operador) | Correta no fluxo OZ 5.6.1: `_spendAllowance` le `allowance()` sobrescrito e chama `_approve(..., false)` sem regravar a geracao. Renovacao apos vencimento sem revogacao mantem a geracao (decisao do ADR). Custo: 2 chamadas externas ao registro por `transferFrom`. |
| Media/operacional (ultimo admin; atestador) | `check-deploy` reforcado; procedimento no ADR e no plano | Documental; renuncia do ultimo admin continua possivel (multisig fica para o deploy). |

## Verificacao (Claude, 28/11/2026)

O Codex parou pelo limite de uso da conta antes de escrever `build-fix1.md`; a propagacao ja estava feita. O Claude reexecutou tudo:

| Suite | Comando | Resultado |
|---|---|---|
| Solidity padrao | `npx hardhat test solidity` | 189 passing |
| Solidity ampliado | `npx hardhat test solidity --test-profile deep` | 189 passing |
| Z3 | `python -m pytest verification/z3` | 918 passed |
| Certora local | `verification/certora/check-local.ps1` | 14/14 configurations passed (so compilacao e tipagem) |
| API | `python -m pytest` em `apps/api` | 61 passed |
| Catalogo web | `python -m glina_api.exportar` comparado ao `explicacoes.json` | identico |
| Web | `npm run typecheck`, `npm test`, `npm run build` | ok, 47 passed, build ok (com `node_modules` instalado de verdade; junction fora da arvore quebra o build hermetico do Next) |
| Deploy local | Ignition em processo, `check-deploy.ts`, `smoke-sepolia.ts` | ok; mercado sem credencial e sem saldo; sucesso no bloco 59 e revert minerado no bloco 60 (chain 31337) |
| Segredos | `node scripts/check-secrets.mjs` | 0 linhas suspeitas |

## Pendencias

- Nova revisao independente do Codex sobre o diff de contratos, quando houver credito (o Claude revisou acima; falta a segunda opiniao exigida pela SPEC 13).
- Prover Certora (acesso pendente).
