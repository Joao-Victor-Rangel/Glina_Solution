# Revisao adversarial do Claude sobre as especificacoes Certora (rodada CVL-1)

Revisor: Claude (sessao principal). Autor das specs: Codex (`docs/codex-tasks/build-certora.md`). Escrita antes de ler a revisao cruzada do Codex, para manter a independencia.

Reexecucao: `verification/certora/check-local.ps1` → `Certora local: 11/11 configurations passed.` (147 s, so compilacao e tipagem local, nada enviado a nuvem). Nenhuma regra foi verificada pelo Prover; o status maximo e `compila-local`.

| # | Sev. | Onde | Problema | Correcao pedida |
|---|---|---|---|---|
| C1 | media | `CompliantToken.spec` `transferChecks`, `delegatedChecks`, `issuePreviewEquivalence` | So afirmam `preview <=> sucesso`; o `Reason` devolvido nao e verificado. A interface (R05) explica a rejeicao a partir do motivo: um mutante que devolve `LOCKUP_ACTIVE` quando o problema e `RECIPIENT_NOT_APPROVED` passa em todas as regras. | Regra que fixa a ordem de prioridade dos motivos (pausa, endereco, remetente, destinatario, jurisdicoes, saldo, carencia, teto, allowance) e um mutante `motivo-trocado`. |
| C2 | media | `SecondaryMarket.spec` (`acceptIsAtomic`, `marketDoesNotTakeCustody`, `competingProposal...`) | Todas assumem `o.asset == assetToken && paymentToken() == brl` com tokens reais. O achado ALTO da SEC-1 (token adversarial listado) fica fora do escopo por `require`, sem registro formal. | Manter a regra principal com tokens do projeto, e adicionar uma regra com token arbitrario (`DISPATCHER` sobre um mock que mente `balanceOf`) marcada como contraexemplo esperado ate a correcao FIX-1; depois da FIX-1, regra de listagem. |
| C3 | baixa | `nominalFeeCapped` | Limita so os bps nominais; o arredondamento para cima permite tarifa de 1 centavo sobre bruto de 1 centavo (100% efetivo), achado ja confirmado no Z3. | Regra explicita do limite efetivo (`fee <= maxFee` e `fee <= ceil(gross*bps/10000)`) e documentar o minimo de 1 centavo como decisao de projeto. |
| C4 | baixa | `issuePreviewEquivalence` | A equivalencia exclui o papel de emissor: `canIssue` devolve OK para quem nao e emissor e a execucao reverte. Correto como especificacao do codigo atual, mas e uma lacuna de UX. | Registrar como divergencia consulta/execucao conhecida; a interface deve checar o papel antes. |
| C5 | baixa | comentarios de `CompliantToken.spec` | Mojibake (`ConservaÃ§Ã£o`) em varios comentarios: arquivo com dupla codificacao. | Regravar em UTF-8. |
| C6 | info | `support/toolchain.ps1`, README | O roteiro local depende de JDK e solc em `verification/.tools` (ignorado). Reprodutivel neste notebook; num clone limpo/CI precisa instalar Java 21 e solc 0.8.28. | Documentar no README e, opcionalmente, job manual no CI so de compilacao local. |

Pontos fortes: regra parametrica `onlyMovementRoutes` sobre todos os seletores; conservacao com ghost + hook e `usum`; equivalencia consulta/execucao nas duas direcoes; regras `satisfy` por caminho; `rule_sanity: basic`; mutantes por guarda; liquidacao com tokens reais e saldo zero do mercado.
