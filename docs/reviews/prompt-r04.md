Voce e o revisor adversarial (Codex) do projeto Glina Nexus. O implementador foi o Claude.
Leia SPEC.md (secoes 3.4, 6.1, 6.2, 6.3 e 10.2), economics/README.md e todos os arquivos em
economics/glina_econ e economics/tests.

Objetivo: achar falhas MATEMATICAS reais na entrega R04 (formacao de preco transparente) e no
nucleo analitico que o R09 (simulacao economica) vai reutilizar: memoria de calculo, valor
presente e paridade coberta, barganha de Nash ponderada sobre (P, F) e matching por LP.

Procure especificamente:
1. Formulas versus SPEC: B = Qx(1+s_b), V = Qx(1-s_v)(1-delta), u_b = B - QP - F, u_v = QP - V,
   margem incremental da instituicao contra o cenario sem P2P (taxa bruta nao e lucro). Confira
   o exemplo ficticio da 6.1 numero a numero (B=620, V=551, 590,85, 29,15, 585, 34, 5,85, 69).
2. Unidades e bases temporais: r e T na mesma base, conversao de taxas e prazos (du252, dc365),
   paridade coberta F = x(1+r_BRL)^T/(1+r_FX)^T, sinais e direcao da cotacao (BRL por unidade).
3. Arredondamento: Decimal vs float, ROUND_HALF_EVEN por perna, conservacao
   (pago = recebido + taxa), diferencas de centavo que possam mudar decisoes ou sinais.
4. Dupla contagem de desagio temporal, spread comercial e penalidade (inclusive descontar o
   forward duas vezes, ou aplicar penalidade sobre base errada); a convencao tempo -> spread ->
   penalidade e defensavel?
5. Contrafactual da instituicao: a margem primaria perdida esta modelada sem dupla contagem com
   o spread e a penalidade? A identidade u_b + u_v + F = B - V e a observacao de que o P2P so
   redistribui quando ambos usariam o canal direto estao corretas?
6. Barganha: a forma fechada e de fato o otimo (concavidade, mudanca de variaveis, enumeracao
   de faces da caixa)? O criterio de viabilidade e exato (nem falso positivo nem falso
   negativo)? Casos S = 0, K < 0, pesos extremos, limites que se cruzam, taxa_min None. Mostre
   um contraexemplo numerico se discordar. As baselines (preco medio e taxa fixa) estao bem
   definidas e comparaveis?
7. LP de matching: restricoes de saldo, demanda, concentracao e compatibilidade de preco
   corretas? Objetivo maximiza excedente? Algum caso em que o LP sugere algo que a regra on-chain
   necessariamente rejeitaria sem que isso seja sinalizado?
8. Testes que passam mas nao provam o que dizem provar (tolerancias frouxas, verificacao
   numerica que nunca exercita um limite, casos triviais).

Regras: nao altere arquivos. Nao invente resultados de execucao; se afirmar que algo esta
errado, mostre o contraexemplo numerico (entradas e saida esperada vs. obtida) ou o trecho de
codigo. Separe o que e erro matematico do que e decisao de modelagem discutivel.

Responda em portugues, neste formato:
## Achados
Para cada um: severidade (alta/media/baixa), arquivo:linha, descricao, contraexemplo, correcao
sugerida e teste que deveria existir.
## Decisoes discutiveis
## O que esta correto
