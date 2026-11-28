Voce e o economista e matematico do projeto Glina Nexus (Hacklab Glina 2026, Desafio 9). Leia SPEC.md inteiro,
com atencao as secoes 2.1, 3, 5, 6, 7 e 10, e os contratos em contracts/src (para saber o que ja existe on-chain).
Nao altere arquivos. Sua resposta final sera salva como documento de pesquisa do projeto.

Tarefa: pensar o problema economica e matematicamente, com rigor, e produzir um documento que o time possa
implementar e defender diante dos jurados. Nao e revisao de codigo.

1. Modelo de mercado. Formalize os agentes (comprador, vendedor, instituicao, novos clientes), suas alternativas
   externas (comprar/resgatar no primario) e utilidades. Derive a faixa de preco P sem arbitragem e a regiao
   viavel (P, F) em que comprador e vendedor ganham com o P2P. Use os numeros ficticios da secao 6.1 como exemplo
   trabalhado e confira cada conta.
2. Canibalizacao e margem da instituicao. Modele a fracao das negociacoes P2P que teriam ido ao primario
   (canibalizacao) versus demanda nova e novos clientes. Escreva a margem incremental da instituicao contra o
   contrafactual sem P2P e derive a condicao para o P2P ser vantajoso para ela. Calcule a tarifa minima que
   deixa a instituicao indiferente e mostre como ela depende da taxa de canibalizacao, dos spreads e da penalidade.
3. Tarifa otima. Compare (a) barganha de Nash a tres partes sobre (P, F) com utilidades afins, incluindo forma
   fechada, condicoes de viabilidade e estatica comparativa nos pesos; e (b) um desenho em dois estagios em que a
   instituicao fixa F (lider) e comprador e vendedor barganham P (seguidores). Diga qual e mais defensavel como
   politica de produto e por que. Aponte quando nao existe acordo e como o sistema deve comunicar isso.
4. Cambio futuro e desagio (6.2). Separe desagio temporal, spread e penalidade sem dupla contagem; discuta paridade
   coberta de juros, risco cambial e o que muda se o vendedor tem horizonte T. Exemplo numerico.
5. Incentivos e riscos de mercado: selecao adversa, frontrunning entre proposta e aceite, manipulacao do preco de
   referencia, concentracao, liquidez baixa. Quais desses o desenho on-chain atual ja mitiga e quais exigem regra.
6. Digital Twin (6.4) como experimento cientifico: processos de chegada, modelo de demanda e heterogeneidade,
   parametros com faixas justificadas (todos ficticios, diga isso), cenarios A sem P2P, B tarifa fixa, C tarifa
   otimizada, sementes comuns, numero de replicacoes, metricas, testes estatisticos e intervalos de confianca,
   analise de sensibilidade. Escreva H2 como hipotese testavel e diga que resultado a refutaria.
7. Modelo formal M=(S,A,F,I) da secao 3: liste as invariantes, diga quais sao indutivas e quais precisam ser
   fortalecidas, e esboce a prova de preservacao para as quatro guardas ja implementadas em
   contracts/src/CompliantToken.sol, separando invariantes de guardas dependentes do tempo (3.2).
8. Recomendacoes concretas de implementacao: funcoes e parametros para o modulo de precos (economics/) e para a
   simulacao, e o que mostrar na tela como memoria de calculo.

Regras: nao invente dados empiricos nem resultados de simulacao; tudo que for parametro e ficticio e deve ser dito.
Mostre as derivacoes (passo a passo, em LaTeX simples com $...$). Quando uma afirmacao depender de hipotese,
explicite a hipotese. Se encontrar erro ou ambiguidade na SPEC, aponte com contraexemplo.

Responda em portugues, com secoes numeradas como acima, e termine com "Resumo para o pitch" (5 a 8 frases) e
"Limitacoes".
