Voce e o revisor adversarial (Codex) do projeto Glina Nexus. O implementador foi o Claude.
Leia SPEC.md (secoes 3.2, 3.3, 4.1, 4.2 e 10) e os arquivos em contracts/src e contracts/test.

Objetivo: achar falhas reais na entrega R01 (quatro guardas no proprio ativo: carteira aprovada,
jurisdicao por grupo de elegibilidade, carencia na emissao e teto de concentracao), aplicadas em
transfer, transferFrom, emissao e resgate.

Procure especificamente:
1. Qualquer caminho que mova saldo sem passar pelas guardas, ou em que canTransfer diga OK e a
   execucao reverta (ou o contrario).
2. Contraexemplos para as propriedades da secao 3.3 (conservacao, autorizacao, carencia,
   concentracao, jurisdicao, governanca, privacidade).
3. Erros de borda: tempo exato de expiracao e de fim de carencia, valor 0, autotransferencia,
   teto reduzido abaixo do saldo, trava somada em emissoes sucessivas, resgate de carteira revogada.
4. Problemas de governanca e papeis (quem pode o que, limites, eventos).
5. Vazamento de dado pessoal em storage, eventos ou erros.
6. Testes que passam mas nao provam o que dizem provar (ex.: invariante fraca, handler que nunca
   exercita um caminho).

Regras: nao altere arquivos. Nao invente resultados de execucao; se afirmar que algo quebra, mostre
a sequencia exata de chamadas (contraexemplo) ou o trecho de codigo. Separe o que e bug do que e
decisao de projeto discutivel.

Responda em portugues, neste formato:
## Achados
Para cada um: severidade (alta/media/baixa), arquivo:linha, descricao, contraexemplo, correcao
sugerida e teste que deveria existir.
## Decisoes discutiveis
## O que esta correto
