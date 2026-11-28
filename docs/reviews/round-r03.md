# Rodada R03-1 — mercado secundario (28/11/2026)

- Implementacao: Claude, commit `85a9302` em `feat/r03-market` (`contracts/src/SecondaryMarket.sol`, testes `Market.t.sol`, `MarketBase.t.sol`, `MarketInvariant.t.sol`).
- Revisao adversarial: Codex CLI, `codex exec -s read-only` (sem permissao de escrita). Prompt: `docs/reviews/prompt-r03.md`. Parecer integral: `docs/reviews/codex-r03.md`.
- O Codex nao executou testes; os achados foram deduzidos do codigo, com contraexemplos.

## Achados

| # | Severidade | Achado do Codex | Decisao | Mudanca | Teste |
|---|---|---|---|---|---|
| 1 | alta (condicionada a listagem) | Ativo listado arbitrario podia reportar sucesso em `transferFrom` sem entregar; o mercado gravava `Executed` e cobrava o BRL | aceito | Listagem so aceita `TokenizedCurrency` com codigo, mesmo `IdentityRegistry` do BRL, `currencyCode` nao vazio e diferente de BRL; pagamento exige `currencyCode == "BRL"`; cada perna confere o delta real de quem envia e de quem recebe (`LegNotDelivered(leg)`) | `test_Listing_RejectsNonCurrency`, `test_Atomic_LyingTokenRejected` |
| 2 | media | `feeRecipient` podia mudar entre proposta e aceite (tarifa para outra carteira ou ordem bloqueada) | aceito | Destinatario congelado na proposta, incluido no `termsHash` e no evento `ProposalSubmitted`; rotacao vale so para propostas novas | `test_FeeRecipientFrozenAtProposal`, `test_Events` |
| 3 | media | `previewSettlement` dava OK e o token revertia quando vendedor = destinatario da tarifa (teto somado) | aceito | Destinatario nao pode ser comprador nem vendedor (`FeeRecipientIsParty`): as tres pernas creditam carteiras distintas e a checagem perna a perna fica exata. O teste de atomicidade da terceira perna passou a usar um ativo com gancho que revoga a tesouraria durante a perna 1 (falha real no token BRL depois de duas pernas executadas), conferindo saldos, allowances, credencial e status | `test_FeeRecipientIsPartyRejected`, `test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack`, `testFuzz_PreviewMatchesExecution` (agora com teto de BRL na fronteira 58.400–58.600) |
| 4 | media | Versao de politica (SPEC 4.3) fora do compromisso | aceito | Versoes de politica do ativo e do BRL congeladas na proposta e no `termsHash`; aceite reverte com `PolicyVersionChanged(token, committed, current)` se qualquer uma mudou, mesmo com parametros iguais | `test_PolicyVersionChanged_BlocksPendingProposal` |
| 5 | baixa | Cancelamento so por id podia atingir outra ordem do mesmo autor apos reorganizacao | aceito | `cancelOffer(id, expectedOfferHash)` e `cancelProposal(id, expectedTermsHash)` | `test_CancelRequiresMatchingHash` |
| 6 | baixa | O proprio mercado podia ser destinatario da tarifa e acumular BRL | aceito | `address(this)` rejeitado no construtor e em `setFeeRecipient` | `test_MarketCannotBeFeeRecipient`, `invariant_MarketHoldsNothing` |

## Decisoes discutiveis levantadas pelo Codex

| Tema | Decisao | Justificativa / mudanca |
|---|---|---|
| Taxa vigente no aceite (admin pode subir ate `maxFee`) | mantido | `maxFee` e o compromisso do comprador e o teto rigido e 2%; testado em `test_Fee_RaisedAfterProposal_MaxFeeProtects` |
| Allowance compartilhada entre propostas | mantido | Cada proposta e compromisso independente ate cancelar/expirar; a interface deve recomendar aprovacao exata e mostrar propostas abertas |
| Teto de 2% e nominal; em 1 centavo de bruto a tarifa arredonda para 1 centavo | mantido | Consequencia do arredondamento para cima (impede tarifa zero por fracionamento); `maxFee` limita em centavos; testado em `test_Fee_AndGross_RoundUp` |
| `previewSettlement` cobre so as pernas | mantido | Documentado no NatSpec: estado, pausa, listagem, versao e `maxFee` sao verificados no aceite; a interface simula `acceptProposal` |
| Reentrancia de leitura / callback que engole o revert | aceito (teste) | `test_Reentrancy_Blocked` agora tambem cobre gancho que captura o revert e segue: a reentrada nao tem efeito e a liquidacao ocorre uma unica vez; reentrada em `cancelProposal` incluida |
| Invariantes aceitam zero liquidacoes e nao checam deltas | aceito parcialmente | Handler confere os deltas de cada liquidacao contra a formula do modelo (`invariant_SettlementDeltasMatchModel`); `test_HandlerSettlesAndBlocksReplay` garante que o handler liquida; sondagem manual (`ghost_settlements < 2` falha) mostrou varias liquidacoes por sequencia |
| Dominio dos hashes e decimais diferentes de 2 | aceito (teste) / mantido | `test_HashDomain_ChainAndInstance`; decimais: a listagem so aceita `TokenizedCurrency` (2 casas fixas) |
| EIP-712 (SPEC 4.4) | mantido fora do MVP | Opcional nesta entrega; o fluxo on-chain autentica por `msg.sender` e amarra termos por hash |

Resultado apos correcoes: `npx hardhat test solidity` → **94 passing** (inclui 47 testes de mercado em `Market.t.sol`, 3 fuzz de mercado com 1000 execucoes cada, 5 invariantes de mercado com 64 sequencias de profundidade 50 e 1 teste dirigido do handler). Hardhat 3.23.0, solc 0.8.28, OpenZeppelin 5.6.1.
