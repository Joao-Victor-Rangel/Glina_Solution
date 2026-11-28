Voce e o revisor adversarial (Codex) do projeto Glina Nexus. O implementador foi o Claude.
Leia SPEC.md (secoes 3.2, 3.3 propriedade "Lastro", 4.1 ReserveOracle, 5 inteira e 10),
docs/adr/0001-single-movement-point.md e os arquivos em contracts/src e contracts/test, com foco em
contracts/src/ReserveOracle.sol, contracts/src/TokenizedCurrency.sol, as mudancas em
contracts/src/CompliantToken.sol (Reason estendido no fim, hooks `_issueCheck`, `_beforeIssue`,
`_afterRedeem`) e contracts/test/Reserve.t.sol e Base.t.sol.

Objetivo: achar falhas reais na entrega R10 (lastro simulado, atestacoes EIP-712 e bloqueio de
emissao). Regra central: R_c >= k_c (L_c + q), com k_c em pontos-base (10000 = 1,0), checada a cada
emissao com uma atestacao valida no momento da execucao. Deficit deve ser aceito e registrado,
nunca rejeitado; transferencias e resgates continuam em deficit. Desenho adotado: a reserva
efetiva desconta resgates feitos depois da fotografia do custodiante (`redeemedMark` assinado).

Procure especificamente:
1. Validacao de assinatura: dominio EIP-712 (nome, versao, chainId, contrato verificador),
   typehash e codificacao da struct, maleabilidade, assinatura malformada, signatario sem papel,
   atestador revogado, atestacao de um token aplicada a outro, relayer que altera campos.
2. Replay e ordenacao: sequencia estritamente crescente por token, atestacao antiga retida por um
   relayer, `issuedAt` nao monotono, sequencia enorme que trave o oraculo, fork de cadeia.
3. Validade no momento da execucao: atestacao vencida sem transacao intermediaria, fronteira exata
   de `validUntil`, `issuedAt` futuro, validade maior que `MAX_VALIDITY`, revogacao de emergencia.
4. Arredondamento e overflow da checagem de cobertura (`CoverageMath`: teto da divisao, produto
   em 512 bits, `maxIssuable`), divergencia entre `canIssue`, a execucao, `reserveStatus` do token
   e `coverageOf` do oraculo; emissao concorrente no mesmo bloco.
5. Tratamento de deficit: registro e evento de incidente, modo restrito, retorno ao normal, efeito
   de resgates e da mudanca de k; a marca de resgates (`redeemedMark`, `totalRedeemed` modular) esta
   correta ou abre um caminho para superemissao ou para bloqueio indevido?
6. Governanca do atestador e de k: quem concede ATTESTOR_ROLE, quem troca o oraculo, limites de k,
   o que um admin ou atestador comprometido consegue fazer, eventos de registro.
7. Testes que passam mas nao provam o que dizem provar (ex.: fuzz com limites que escondem casos,
   handler de invariante que nunca exercita emissao rejeitada ou aceita, modelo que copia o contrato).

Regras: nao altere arquivos. Nao invente resultados de execucao; se afirmar que algo quebra, mostre
a sequencia exata de chamadas (contraexemplo) ou o trecho de codigo. Separe o que e bug do que e
decisao de projeto discutivel.

Responda em portugues, neste formato:
## Achados
Para cada um: severidade (alta/media/baixa), arquivo:linha, descricao, contraexemplo, correcao
sugerida e teste que deveria existir.
## Decisoes discutiveis
## O que esta correto
