# Continuacao da rodada CVL-2 (especificacoes formais Certora)

Contexto: este e um projeto academico de verificacao formal dos nossos proprios contratos (hackathon, testnet, dados ficticios). Uma sessao anterior comecou a rodada CVL-2 e parou no meio. A arvore de trabalho ja contem as alteracoes parciais dela (`git status` e `git diff` mostram o que mudou desde o commit `dc0f212`). Continue a partir desse estado; nao descarte o que ja foi feito sem motivo.

Objetivo da rodada: melhorar a cobertura das especificacoes CVL segundo duas revisoes de qualidade:
- `docs/reviews/claude-certora-review.md` (itens C1 a C6);
- `docs/reviews/codex-certora-crossreview.md` (18 itens).

Para cada item: ajuste a especificacao, o harness ou as variantes de cobertura, ou justifique por escrito por que fica para depois (ex.: depende da correcao de contrato FIX-1, ou e limite do Prover).

Termos usados aqui:
- "variante de cobertura": copia de um contrato com uma verificacao removida, usada para mostrar que alguma regra detecta a remocao (teste de mutacao de especificacao). Ficam em `verification/certora/mutantes/`.
- "token de teste nao conforme": dublo de ERC-20 cujo `balanceOf` nao reflete a transferencia, ja usado nos testes Solidity do repositorio; serve para registrar formalmente o limite conhecido do mercado (item SEC-1 em `docs/review-log.md`) como contraexemplo esperado, sem esconde-lo por `require`.

Itens a cobrir (ordem de prioridade): precisao do codigo `Reason` com a ordem de prioridade usada pela interface; liquidacao tudo-ou-nada com falha na 2a e na 3a perna (ghost persistente e `satisfy` para cada ponto); pos-condicoes de `approve` e do debito de allowance finita/infinita; identificadores de papeis distintos e mudancas de `hasRole`/pausa/politica/versao/oraculo so pelos seletores previstos; invariantes do mercado com contadores de slots e status derivado do relogio; lastro com troca de oraculo; tarifa efetiva minima de 1 centavo; consulta `canIssue` x papel de emissor; comentarios em UTF-8; reprodutibilidade em clone limpo (README e job manual opcional so de compilacao local).

Regras: sem rede, sem nuvem Certora, sem chave, sem commit/push, sem alterar `contracts/src`. Rode `verification/certora/check-local.ps1` (compilacao e tipagem local, Java e solc em `verification/.tools`) ate todas as configuracoes passarem e cole a saida real.

Entrega: `docs/reviews/round-cvl2.md` (tabela item x decisao x mudanca x regra/variante que cobre; o que fica para o Prover; o que depende da FIX-1); atualize `docs/verificacao-formal.md` e `verification/certora/README.md`; mensagem final com contagens e status.
