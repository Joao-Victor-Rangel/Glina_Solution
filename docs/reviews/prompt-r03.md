Voce e o revisor adversarial (Codex) do projeto Glina Nexus. O implementador foi o Claude.
Leia SPEC.md (secoes 4.1, 4.2, 4.3, 4.4, 6.1 e 10), docs/adr/0001-single-movement-point.md,
contracts/src/SecondaryMarket.sol, contracts/src/CompliantToken.sol, contracts/src/TokenizedCurrency.sol
e os testes contracts/test/MarketBase.t.sol, contracts/test/Market.t.sol e
contracts/test/MarketInvariant.t.sol.

Objetivo: achar falhas reais na entrega R03 (mercado secundario P2P entre moeda tokenizada USD/EUR/GBP
e BRL ficticio de pagamento). Fluxo: vendedor publica oferta (quantidade, preco minimo, prazo);
comprador envia proposta (preco, tarifa maxima, prazo) amarrada ao hash da oferta; vendedor aceita uma
proposta especifica amarrada ao hash dos termos; a liquidacao move moeda vendedor->comprador, BRL
comprador->vendedor e tarifa comprador->destinatario, atomicamente, por `transferFrom` com allowance,
sem escrow. Preenchimento integral apenas. `gross` e `fee` arredondam para cima.

Procure especificamente:
1. Atomicidade: qualquer sequencia em que uma perna se mova e outra nao; estado (status Executed)
   gravado sem a liquidacao completa, ou liquidacao sem o status.
2. Replay e ordem repetida: oferta ou proposta liquidada mais de uma vez; proposta reaproveitada em
   outra oferta; ids reatribuidos em reorganizacao; colisao ou fraqueza nos hashes de termos
   (`offerHash`, `termsHash`), inclusive dominio (chainId, endereco do contrato).
3. Front-running entre proposta e aceite: o vendedor, o comprador, o admin de tarifa, o admin do
   mercado ou um terceiro conseguem mudar preco, quantidade, tarifa ou destinatario em prejuizo da
   outra parte? `maxFee` protege de fato? Troca de `feeRecipient` entre proposta e aceite?
   Cancelamento/expiracao em corrida com o aceite?
4. Abuso de allowance: alguem consegue consumir allowance do vendedor ou do comprador fora do que
   ele assinou (outra oferta, outra proposta, outro valor, outro chamador)? Allowance infinita e
   propostas multiplas do mesmo comprador.
5. Arredondamento da tarifa e do valor bruto: preco efetivo abaixo do pedido, tarifa acima do teto
   ou de `maxFee`, tarifa zero por fracionamento, overflow em `gross + fee`, unidades com decimais
   diferentes de 2.
6. Reentrancia: caminhos de chamada externa (tokens, SafeERC20), ordem checks-effects-interactions,
   funcoes sem `nonReentrant`, views lidas no meio da liquidacao.
7. Desenho sem escrow: o mercado cria alguma excecao as guardas dos tokens (SPEC 4.3)? A
   pre-validacao `canTransferFrom` pode divergir da execucao? Casos em que `previewSettlement` diz OK
   e o aceite reverte, ou o contrario, e se o motivo (`SettlementBlocked(leg, reason)`) e correto.
8. Eventos e historico: e possivel reconstruir o historico (aberta, cancelada, expirada, executada,
   sem efeito) so com eventos e timestamps de bloco? Falta algum campo? Algum dado pessoal em
   storage, eventos ou erros?
9. Governanca: papeis (FEE_ADMIN, MARKET_ADMIN), pausa, listagem e retirada de ativo, limites.
10. Testes que passam mas nao provam o que dizem provar (fuzz com dominio estreito, invariante que
   nunca liquida, teste de reentrancia que nao exercita o caminho real).

Regras: nao altere arquivos. Nao invente resultados de execucao; se afirmar que algo quebra, mostre
a sequencia exata de chamadas (contraexemplo) ou o trecho de codigo. Separe o que e bug do que e
decisao de projeto discutivel.

Responda em portugues, neste formato:
## Achados
Para cada um: severidade (alta/media/baixa), arquivo:linha, descricao, contraexemplo, correcao
sugerida e teste que deveria existir.
## Decisoes discutiveis
## O que esta correto
