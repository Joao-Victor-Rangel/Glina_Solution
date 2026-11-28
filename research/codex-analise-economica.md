# Glina Nexus — Modelo econômico, experimento e propriedades formais

**Hacklab Glina 2026 · Desafio 9**

O P2P cria valor para comprador e vendedor quando o custo total de comprar fica abaixo da melhor alternativa do comprador e o valor líquido de vender fica acima da melhor alternativa do vendedor. Para a instituição, o critério é diferente. A tarifa precisa cobrir o custo do P2P e a margem primária que a negociação realmente desloca, descontada a contribuição incremental de novos negócios. No exemplo da SPEC, os mesmos **R$ 69** que podem ser distribuídos entre os participantes também podem representar **R$ 69 de margem primária perdida**. O que decide entre esses casos é o contrafactual.

Todos os preços, taxas, custos, pesos e parâmetros experimentais deste documento são **fictícios**. Os exemplos são cálculos analíticos. O Digital Twin abaixo é um protocolo de experimento, sem resultados observados. [SPEC.md, §§ 2.1 e 6](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:151>)

## 1. Modelo de mercado

### Agentes e alternativas

Considere um lote fixo de $Q>0$ unidades de moeda estrangeira, $x>0$ em BRL por unidade, preço P2P $P$ na mesma unidade e tarifa total $F\ge0$ em BRL, paga pelo comprador. O vendedor recebe $QP$. Começamos com liquidação imediata, utilidades quase lineares em BRL e ativos equivalentes nos dois canais. A equivalência exige que o lote e as contrapartes possam executar as alternativas usadas na comparação.

- **Comprador.** Valora o lote em $W_b$ e obtém $U_b=W_b-QP-F-k_b$ no P2P, onde $k_b$ é sua fricção em BRL. A alternativa $d_b$ é a melhor entre comprar no primário, esperar, usar outro canal modelado ou desistir. Defina $B^*=W_b-d_b-k_b$, seu desembolso máximo no P2P.
- **Vendedor.** Possui o lote e obtém $U_v=QP-k_v$. A alternativa $d_v$ é a melhor entre resgatar agora, manter a moeda, vender depois ou usar outro canal modelado, em equivalente certo de BRL de hoje. Defina $V^*=d_v+k_v$, seu recebimento mínimo antes da fricção P2P.
- **Instituição.** Sua alternativa é operar sem o negócio P2P e receber a margem de contribuição das operações que ocorreriam nesse cenário. No P2P, recebe $F$, incorre em custos e pode ganhar negócios adicionais. A seção 2 formaliza o saldo.
- **Clientes potenciais.** Decidem se entram comparando o benefício esperado do melhor canal disponível, líquido do custo de cadastro e aprendizado, com ficar fora. Depois de entrar, podem comprar no primário ou negociar no P2P. A existência do P2P pode induzir cadastro sem que a primeira operação seja P2P.

### Faixa de preço e participação

Na hipótese da § 6.1, compra e resgate imediatos são as melhores alternativas e as fricções próprias do P2P são zero. Com spreads $s_b,s_v$ e penalidade de resgate antecipado $\delta$, temos:

$B=Qx(1+s_b),\qquad V=Qx(1-s_v)(1-\delta).$

Escreva $b=B/Q$ e $v=V/Q$. Sem tarifa, a faixa que faz sentido para as duas pontas é $v\le P\le b$. Com tarifa, há duas perguntas distintas:

1. **Há arbitragem imediata entre os canais?** Comprar no P2P e resgatar no primário renderia $V-QP-F$. Comprar no primário e vender no P2P renderia $QP-B$. Para que nenhum desses dois ciclos tenha lucro, é preciso $P+F/Q\ge v$ e $P\le b$. Isso pressupõe execução imediata e reversível do mesmo lote, nas quantidades e condições cotadas. Se a compra primária cria carência, por exemplo, o segundo ciclo pode ser inexequível.
2. **As duas pontas preferem a negociação P2P?** Pelos preços de reserva, os ganhos são $g_b=B^*-QP-F$ e $g_v=QP-V^*$. Ambos ganham estritamente quando

   $0\le F<B^*-V^*,\qquad \frac{V^*}{Q}<P<\frac{B^*-F}{Q}.$

   A derivação vem de $QP>V^*$ para o vendedor e $QP<B^*-F$ para o comprador. O intervalo tem largura $(B^*-V^*-F)/Q$. Nas fronteiras há indiferença de pelo menos uma ponta. No caso da SPEC, substituir $B^*=B$ e $V^*=V$ dá a faixa de participação baseada no primário.

Se o comprador prefere ficar fora a pagar o preço primário, sua disposição a pagar pode ficar abaixo de $B$. Se o vendedor prefere esperar, sua reserva pode ficar acima de $V$. A faixa calculada com preços primários é, portanto, um caso particular.

### Exemplo trabalhado da § 6.1

| Item | Cálculo | Resultado |
|---|---|---:|
| Referência do lote | $100\times6{,}00$ | R$ 600,00 |
| Spread de compra | $(6{,}20-6{,}00)/6{,}00$ | $3{,}333\ldots\%$ |
| Spread de recompra | $(6{,}00-5{,}80)/6{,}00$ | $3{,}333\ldots\%$ |
| Compra primária | $100\times6{,}20$ | R$ 620,00 |
| Recompra bruta e penalidade | $100\times5{,}80=580$, com $5\%\times580=29$ | R$ 551,00 líquidos |
| Principal P2P | $100\times5{,}85$ | R$ 585,00 |
| Total do comprador | $585{,}00+5{,}85$ | R$ 590,85 |
| Economia do comprador | $620{,}00-590{,}85$ | R$ 29,15 |
| Ganho do vendedor | $585{,}00-551{,}00$ | R$ 34,00 |

A tarifa é R$ 5,85 brutos. Àquela tarifa, a faixa de ganho estrito é $5{,}51<P<6{,}1415$ BRL/EUR. Os usuários somam R$ 63,15 de ganho, e $63{,}15+5{,}85=69{,}00=B-V$. A expressão “as vantagens somam 69 reais” da SPEC é ambígua. R$ 69,00 é a diferença entre as alternativas primárias, distribuída aqui entre os dois usuários e a **receita bruta** da instituição. A contribuição incremental da instituição é calculada a seguir. [SPEC.md, § 6.1](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:153>)

## 2. Canibalização e margem da instituição

### Contrafactual por ponta

Uma compra P2P pode substituir uma compra primária, enquanto a venda correspondente pode vir de alguém que teria mantido a moeda. Também pode ocorrer o inverso. Para lotes homogêneos, sejam $\alpha_b$ e $\alpha_v$ as frações das **pontas** compradoras e vendedoras liquidadas no P2P que executariam no primário sem o P2P, na janela definida. Pode-se registrar também as quatro combinações de migração. Com lotes heterogêneos, calcule a margem perdida por operação e publique as frações tanto por contagem quanto por volume.

Para identificar o efeito dos spreads, suponha que a instituição se abastece e se desfaz da moeda a $x$. Se $k_b^A,k_v^A$ são seus custos variáveis primários por ponta, e a instituição retém a penalidade, as margens de contribuição são:

$m_b=B-Qx-k_b^A=Qxs_b-k_b^A,$

$m_v=Qx-V-k_v^A=Qx[s_v+(1-s_v)\delta]-k_v^A.$

A segunda linha soma o spread de recompra, $Qxs_v$, à penalidade sobre a **recompra bruta**, $Qx(1-s_v)\delta$. Se a instituição retém apenas uma parte da penalidade, apenas essa parte entra em $m_v$. Se custo de reposição, realização do estoque ou hedge diferem de $x$, use esses valores na contabilidade. O spread histórico de uma compra já realizada é receita passada e fica fora da margem perdida de uma venda atual.

### Margem incremental e tarifa de indiferença

Classifique separadamente a demanda que migrou do primário, a demanda induzida de clientes existentes e os clientes cuja entrada foi induzida pelo P2P. Um cliente novo para a instituição também pode ter entrado no cenário sem P2P. Atribua ao P2P somente a diferença entre os cenários. Seja $G$ a contribuição incremental líquida de outras operações induzidas, atribuída por negócio em uma janela explícita. Ela inclui, por exemplo, margem primária adicional de clientes adquiridos, líquida de aquisição e atendimento. Exclui a tarifa do próprio negócio e qualquer parcela já contabilizada na margem primária perdida.

Para custo P2P institucional $k_I$ por negócio, a margem incremental esperada por negócio, no caso homogêneo, é:

$g_I=F-k_I-\alpha_bm_b-\alpha_vm_v+G=F-K,$

$K=k_I+\alpha_bm_b+\alpha_vm_v-G.$

A instituição fica indiferente em $F_{\rm ind}=K$ e ganha estritamente se $F>K$. A menor tarifa não negativa que evita perda é $\max(0,K)$. Se $K<0$, tarifa zero já dá ganho. Com custo fixo incremental $C_0$ por janela e $N$ negócios homogêneos, a condição de carteira é $N(F-K)>C_0$. Se $N$ varia com a tarifa, deve-se avaliar a expressão inteira a cada tarifa candidata. A verificação contábil no simulador é $\Delta\Pi=\Pi_{\rm P2P}-\Pi_A$, com todas as contribuições e custos reconhecidos uma vez em cada cenário.

Mantendo custos, concentração de clientes e frações de migração fixos, sob retenção integral da penalidade:

$\frac{\partial K}{\partial\alpha_b}=m_b,\quad \frac{\partial K}{\partial\alpha_v}=m_v,\quad \frac{\partial K}{\partial s_b}=\alpha_bQx,$

$\frac{\partial K}{\partial s_v}=\alpha_vQx(1-\delta),\qquad \frac{\partial K}{\partial\delta}=\alpha_vQx(1-s_v).$

Essas derivadas são efeitos parciais. Aumentar a penalidade pode também mudar a rota escolhida pelos clientes e o volume P2P. Se $\alpha_b=\alpha_v=\alpha$ e $m_b+m_v>0$, a instituição evita perda variável exatamente quando $\alpha\le(F-k_I+G)/(m_b+m_v)$, considerando $\alpha\in[0,1]$.

**Exemplo fictício.** Com os números da § 6.1, custos primários nulos, $k_I=2$ e $G=0$, temos $m_b=20$ e $m_v=20+29=49$. A tarifa de R$ 5,85 cobre a margem se $3{,}85-69\alpha\ge0$, ou $\alpha\le5{,}58\%$. Com $\alpha=50\%$, a tarifa de indiferença é **R$ 36,50**. Se as duas pontas sempre migrariam do primário, ela sobe a **R$ 71,00**, acima dos R$ 69,00 que comprador e vendedor podem repartir antes da tarifa. Esse é um caso em que existe benefício bilateral aos preços da SPEC, mas nenhuma tarifa preserva ganho para os três.

## 3. Tarifa ótima

### 3.1 Barganha de Nash a três partes

Fixe $Q$, os preços de reserva e $K$. Suponha que as três partes conheçam os pontos de desacordo, que seus ganhos sejam afins em $P,F$ e que nenhuma dessas quantidades mude a composição da demanda durante a barganha. Para pesos $w_b,w_v,w_I>0$, o critério é maximizar $g_b^{w_b}g_v^{w_v}g_I^{w_I}$ sobre ganhos não negativos. Trata-se de uma extensão ponderada do critério de barganha ao problema de três partes do projeto. [Nash, *The Bargaining Problem*](https://jmvidal.cse.sc.edu/library/nash50a.pdf)

Da soma dos ganhos resulta:

$g_b+g_v+g_I=B^*-V^*-K=Z.$

Defina $W=B^*-V^*$ e $\omega_i=w_i/(w_b+w_v+w_I)$. Para $Z>0$, na solução interior maximizamos $\sum_i w_i\log g_i$ sujeito a $\sum_i g_i=Z$. As condições de primeira ordem são $w_i/g_i=\lambda$. Somando $g_i=w_i/\lambda$, obtemos $\lambda=(\sum_i w_i)/Z$. A concavidade estrita dos logs dá a solução única em ganhos:

$g_i^*=\omega_i Z,\qquad F^*=K+\omega_I Z,\qquad P^*=\frac{V^*+\omega_v Z}{Q}.$

Com limite de produto $0\le F\le\bar F$, existe acordo estrito entre os três se $[0,\bar F]\cap(K,W)$ contiver pelo menos uma tarifa. Para $F$ fixo e viável, os usuários repartem $W-F$ nas proporções $w_b:w_v$. Substituindo essa divisão no objetivo, o problema em $F$ se reduz a maximizar $(w_b+w_v)\log(W-F)+w_I\log(F-K)$ mais uma constante. Assim, se a solução interior fica fora dos limites de produto, use o extremo admissível mais próximo e recalcule $P$ com os pesos dos usuários. Se sobram apenas acordos com ganho zero para alguma parte, o produto é zero e os logs ficam indefinidos. Com centavos e lotes discretos, verifique a viabilidade **depois** do arredondamento.

Com $Z$ fixo, aumentar o peso institucional eleva $F^*$ e reduz as parcelas dos usuários. Mantidos os pesos dos demais, aumentar $w_v$ eleva $P^*$, e aumentar $w_b$ reduz $P^*$. Esses efeitos valem no interior. Quando um limite de tarifa está ativo, $F$ permanece no limite até que a solução interior volte ao intervalo. Multiplicar todos os pesos pela mesma constante preserva o acordo.

**Exemplo fictício.** Com $B^*=620$, $V^*=551$, $K=36{,}50$ e pesos iguais, $Z=32{,}50$. Cada ganho contínuo é R$ $10{,}833\ldots$. A solução dá $F=47{,}333\ldots$ e $P=5{,}618333\ldots$ BRL/EUR. Uma liquidação em centavos pode usar principal de R$ 561,83 e tarifa de R$ 47,33. O comprador paga R$ 609,16. Os ganhos são R$ 10,84 para o comprador e R$ 10,83 para cada uma das outras partes.

### 3.2 Tarifa publicada e barganha bilateral

A instituição publica primeiro $F$, ou uma regra que o determine antes da barganha. Dados os preços de reserva, comprador e vendedor repartem $W-F$. Se $\theta\in(0,1)$ é o peso relativo do vendedor, as duas condições de primeira ordem dão:

$g_v=\theta(W-F),\qquad g_b=(1-\theta)(W-F),\qquad P(F)=\frac{V^*+\theta(W-F)}{Q}.$

Uma divisão igual usa $\theta=1/2$. Isso produz o ponto médio da faixa bilateral **já líquida da tarifa**. O ponto médio das cotações primárias pode ser inviável depois de somar $F$.

Como líder, a instituição precisa antecipar quantos negócios serão executados e quais serão deslocados do primário. Com $N(F)$ negócios esperados, $K$ constante e custo fixo, maximizar margem dá $\max_F N(F)(F-K)-C_0$. Se o ótimo for interior e diferenciável, $N(F)+(F-K)N'(F)=0$. Se o perfil das execuções muda com $F$, deve-se recalcular $K(F)$ ou usar diretamente a margem por trajetória. **Exemplo analítico fictício.** Se os excedentes bilaterais dos pares potenciais forem uniformes entre R$ 0 e R$ 69, $N(F)=N_0(1-F/69)$ nesse intervalo. Com $K=36{,}50$ e tarifa contínua, a condição de primeira ordem dá $F=(69+36{,}50)/2=\text{R\$ }52{,}75$. O resultado depende da curva de demanda suposta.

**Política de produto recomendada.** Publicar uma tarifa versionada, conhecida antes da assinatura, e permitir barganha bilateral sobre o preço. Usar Nash a três partes como referência para estudar a divisão do excedente. A tarifa publicada permite explicar cobranças iguais sob a mesma regra e testá-las sobre a carteira inteira. Para o cenário otimizado, proponho escolher em uma grade de tarifas a que maximize a utilidade esperada dos usuários **sujeita à preservação da margem institucional**. Esse objetivo traduz H2 diretamente. Maximizar a margem do líder é um comparador econômico distinto.

Quando $W\le F$, ou o intervalo estrito contém zero valores executáveis na grade monetária, mostrar **“Sem preço que beneficie as duas partes com esta tarifa”**. Quando nenhuma política candidata atende à margem exigida, registrar **“Nenhuma tarifa da grade atingiu a meta de margem no cenário avaliado”**. Quando a economia fecha, mas faltam saldo, elegibilidade ou validade, mostrar o impedimento operacional específico. Um preço economicamente viável pode continuar indisponível para execução.

## 4. Câmbio futuro e deságio

Separe três operações. Primeiro, aplique uma cotação futura de referência $y_T$ à quantidade que será efetivamente vendida. Segundo, aplique as condições comerciais daquela data. Terceiro, traga o fluxo em BRL a valor presente. Para quantidade fixa $Q$, spread de recompra $s_v(T)$, penalidade $\delta_T$ e taxa de desconto anual $r_d$:

$M_T=Qy_T(1-s_v(T))(1-\delta_T),\qquad VP=\frac{M_T}{(1+r_d)^T}.$

O spread monetário é $Qy_Ts_v(T)$. A penalidade é $Qy_T(1-s_v(T))\delta_T$. O deságio temporal é $M_T-VP$. Se $y_T$ já é uma cotação executável **líquida de spread**, a fórmula não reaplica esse spread. Se $M_T$ já é um valor líquido contratado em BRL, basta descontá-lo.

**Paridade coberta de juros.** Para garantir uma unidade de moeda estrangeira em $T$, compre hoje $(1+r_{FX})^{-T}$ unidades e aplique à taxa estrangeira. Financiar essa compra em BRL gera obrigação de $x(1+r_{\rm BRL})^T/(1+r_{FX})^T$ na data final. Sob livre execução das duas estratégias, taxas comparáveis de captação e aplicação, mesmo prazo e ausência de custos, restrições e diferenças relevantes de risco, esse custo deve igualar a cotação a termo:

$F_{0,T}=x\frac{(1+r_{\rm BRL})^T}{(1+r_{FX})^T}.$

A taxa a termo é um preço de hedge sob essas hipóteses. Caso o vendedor fique exposto ao câmbio à vista futuro $X_T$, use cenários ou a distribuição de $X_T$ e calcule o equivalente certo do fluxo descontado. Sob neutralidade ao risco, ele é o valor esperado. Com aversão ao risco, use a função de utilidade aprovada no cenário. Diferenças de funding, liquidez e custos de balanço podem gerar desvios de paridade. [Borio et al., BIS, *Covered interest parity lost*](https://www.bis.org/publications/qr-201609/covered-interest-parity-lost-understanding-cross-currency-basis)

**Exemplo fictício.** Use $Q=100$ EUR, $x=6$, $T=1$ ano, $r_{\rm BRL}=r_d=10\%$, $r_{FX}=4\%$, spread de recompra de $1/30$ e penalidade zero no vencimento. Suponha que o vendedor mantenha exatamente 100 EUR e possa fixar a conversão pela cotação a termo de referência, descontado o spread comercial.

| Etapa | Resultado |
|---|---:|
| Cotação a termo | $6\times1{,}10/1{,}04=6{,}346153\ldots$ BRL/EUR |
| Valor bruto em um ano | R$ 634,62 |
| Valor líquido futuro, após spread | R$ 613,46 |
| Valor presente líquido, calculado antes de arredondar | **R$ 557,69** |
| Diferença temporal sobre o fluxo líquido | R$ 55,77 |
| Resgate imediato com penalidade da § 6.1 | R$ 551,00 |

Esperar com hedge vale R$ 6,69 a mais que resgatar agora. Se for a melhor alternativa, o vendedor deve usar R$ 557,69 como reserva antes de sua fricção P2P. Receber R$ 585 agora dá ganho de R$ 27,31 contra essa alternativa. Sem hedge, cotações futuras fictícias de 5,40 e 6,80 BRL/EUR dão, respectivamente, R$ 474,55 e R$ 597,58 em valor presente líquido. No segundo cenário, esperar rende mais que vender agora a R$ 585. Se os 100 EUR puderem render 4% na própria moeda, a quantidade final vira 104 EUR. Sob as demais hipóteses, o valor presente líquido passa a R$ 580,00.

**Decisão de regra.** Penalidade de resgate é um desconto monetário. Carência é uma restrição à transferência. Se o lote está travado, um preço favorável não habilita a venda P2P imediata. A SPEC deve explicitar se a penalidade pertence só ao resgate ou também à venda econômica antecipada. Contraexemplo à ideia de que o P2P sempre evita a penalidade: um vendedor com 100 EUR integralmente travados pode ter oferta de R$ 585 e resgate de referência de R$ 551, mas a transferência P2P dos 100 EUR será rejeitada enquanto a trava vigorar. O resgate administrativo atual pode queimar esse saldo, segundo uma regra distinta. [SPEC.md, § 6.2](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:163>) [CompliantToken.sol, guardas e resgate](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:196>)

## 5. Incentivos e riscos de mercado

| Risco | O que o contrato atual já cobre | Regra necessária para o mercado |
|---|---|---|
| **Seleção adversa** | Credencial, grupo, saldo e carência excluem operações inelegíveis. | Cotações com prazo curto e renovação explícita. Medir quanto a referência se move a favor ou contra cada ponta após a execução, segmentando por idade da cotação. Informar estado e idade da referência. Um participante pode aceitar seletivamente cotações envelhecidas mesmo tendo credencial válida. |
| **Frontrunning entre proposta e aceite** | O token revalida suas guardas no bloco de execução. `transferFrom` também depende de allowance. | Vincular na assinatura os ativos, as partes e os destinatários, quantidade, principal, tarifa ou limite, nonce, validade e versões. Autorizar o aceite da contraparte prevista ou garantir que qualquer retransmissão produza exatamente a mesma liquidação. Consumir a ordem uma vez, liquidar atomicamente e comunicar o resultado de corridas entre aceite e cancelamento. |
| **Manipulação da referência** | O token não consulta preço. | Usar referência independente do livro, com fonte, timestamp, validade e versão. No hackathon, uma série sintética publicada e reproduzível basta. Se a banda de preços for regra executável, verificar a referência autenticada no aceite e rejeitar referência vencida. Uma nova cotação exige um novo aceite quando altera os valores assinados. |
| **Concentração** | Há teto absoluto para entrada positiva por carteira, inclusive emissão, quando configurado. | Limitar exposição por pessoa requer vínculo entre carteiras e migração controlada. Medir separadamente concentração de estoque, de volume e da profundidade disponível. Dois endereços de uma pessoa podem satisfazer o teto individual e ultrapassar o teto pretendido por pessoa. |
| **Liquidez baixa** | O contrato impede a movimentação de saldo indisponível. | Mostrar profundidade executável, tempo de espera e expiração. Usar lotes claros, prioridade determinística entre propostas equivalentes e retorno ao primário quando disponível. Tratar ausência de contraparte como falta de liquidez, mesmo quando a faixa econômica tem largura positiva. |

A proteção do mercado precisa viver no caminho de liquidação. A assinatura tipada torna os termos verificáveis. Replay e segurança diante da ordem de inclusão exigem regras na aplicação. Nas fontes atuais há registro de identidade, cotas e moedas com guardas de movimentação. Mercado, liquidação de duas pernas e referência cambial autenticada continuam sendo componentes propostos. O agente da § 7 da SPEC pode consultar, explicar e sugerir uma ação. A carteira autoriza o usuário e o contrato decide com o estado vigente. [EIP-712, considerações de segurança](https://eips.ethereum.org/EIPS/eip-712#security-considerations) [SPEC.md, fluxo do mercado](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:133>) [SPEC.md, agentes](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:181>)

## 6. Digital Twin como experimento científico

### Processo gerador e cenários

Use simulação a eventos discretos. Cada replicação começa com os mesmos clientes, inventários, credenciais e reservas simuladas nos três braços. Gere solicitações latentes de compra e venda por processos de Poisson independentes **condicionais a um regime comum** de atividade. Gere chegadas de potenciais clientes em um fluxo próprio. Uma necessidade de venda só vira ordem executável quando o agente possui saldo desbloqueado. Saldos, emissão e resgate evoluem com os eventos de cada braço.

Para comprador $i$, use $W_{bi}=Q_i x_t(1+\eta_i)$ na chegada, com heterogeneidade em $\eta_i$, urgência, fricção e prazo. Para o vendedor, compare resgate imediato e valor de manter a posição, com horizonte e aversão ao risco próprios. Um candidato a cliente entra se o benefício esperado dos canais disponíveis cobrir seu custo de entrada. Registre entradas no primário, entradas via P2P e saídas por desistência ou inatividade. No motor de eventos, uma ordem pode ser preenchida, expirar, voltar ao primário ou ser abandonada. O custo de esperar entra na utilidade quando ocorre. A referência parte de uma trajetória sintética comum, com variação diária em log-preço e saltos em cenários de estresse.

| Parâmetro fictício | Base e variação proposta | Papel no teste |
|---|---|---|
| Chegadas por dia e moeda | 20 compras, 20 vendas e 5 potenciais clientes. Estressar de 2 a 100 solicitações por ponta, com desequilíbrio comprador/vendedor de até 4:1. | Comparar livro esparso, equilibrado e unilateral. |
| Lote e prazo da ordem | Lotes de 10, 30 e 100 unidades. Prazo de 15 minutos a 2 dias. | Cobrir o lote da SPEC, urgência e expiração. |
| Disposição a pagar e entrada | $\eta_i$ truncado entre −5% e 12%. Testar segmentos com distribuições distintas. Custo de entrada entre R$ 0 e R$ 20. | Gerar clientes com e sem demanda ao preço primário e identificar adoção marginal. |
| Spreads, penalidade e horizonte | Spreads de 0,5% a 5% por ponta, penalidade de 0% a 10%, horizonte de 0 a 365 dias. Incluir o ponto da § 6.1. | Variar o tamanho da faixa bilateral e o valor da espera. |
| Câmbio e fricções | Volatilidade anual sintética de 0% a 30%, com cenário de salto de 10%. Custo institucional P2P de R$ 0 a R$ 5 por negócio. Variar as fricções de cada usuário de R$ 0 a R$ 3. | Isolar efeitos de risco, cotação envelhecida e custo por lote pequeno. |
| Migração e aquisição | Cenários de alta e baixa preferência pelo primário e um cenário sem entrada incremental. | Medir $\alpha_b,\alpha_v$ a partir das escolhas pareadas. Usar também os extremos de 0% e 100% como testes da identidade contábil. |

As faixas foram escolhidas para contrastar mecanismos e incluir casos-limite. Elas representam escolhas de desenho, sem calibração empírica.

- **A — Sem P2P.** Primário, espera, entrada e desistência disponíveis conforme as regras do cenário.
- **B — Tarifa fixa.** Como referência fictícia, $F=1\%\times Qx$ no momento da cotação. Usar as regras de preço bilateral e matching de C.
- **C — Tarifa otimizada.** Selecionar previamente uma taxa sobre $Qx$ em uma grade de 0% a 12%, em passos de 0,25 ponto percentual. Maximizar a utilidade dos usuários sujeita ao critério de margem no conjunto de seleção. Congelar a política antes da avaliação. Se nenhuma candidata passar, registrar o bloqueio e reportar o melhor resultado encontrado e a restrição violada.

B e C compartilham expiração, regra de matching, desempate, alternativa primária e tratamento de falhas. No MVP, pare lotes compatíveis com preenchimento integral e desempate por ordem de chegada. Na comparação pareada, uma operação P2P é **migração** na ponta que realizou operação primária em A para a mesma necessidade latente e dentro da janela fixada. Se a necessidade ficou sem atendimento em A e foi atendida no P2P em B/C, registre demanda induzida. Se o cliente só entrou em B/C, registre aquisição incremental como atributo separado. A margem total pareada capta efeitos posteriores que essa classificação local não captura.

### Replicações, métricas e inferência

Proponho 50 sementes de piloto para conferir o simulador, 250 independentes para escolher C e **1.000 replicações pareadas de avaliação** no cenário central. Fixe o cenário central, os cenários de estresse que sustentarão alegações formais e a precisão desejada antes de abrir a avaliação. Em cada replicação, reutilize em A/B/C as chegadas latentes, atributos, choques cambiais e sorteios exógenos. Indexe os sorteios por semente, fonte, agente e necessidade ou data. Uma execução a menos em B não deve deslocar toda a sequência de sorteios de C. Como configuração inicial, use 14 dias de aquecimento e 90 dias medidos, com uma regra comum de valoração terminal para posições mantidas e seguimento das ordens abertas.

Registre por replicação:

- **Instituição:** margem líquida total, receita e contribuição primárias por ponta, tarifas brutas, custos fixos e variáveis, margem perdida e contribuição incremental de clientes.
- **Usuários:** utilidade total em BRL-equivalente sobre a mesma população latente, incluindo quem ficou fora ou teve demanda frustrada. Contabilize compra, venda, espera, cadastro e posições terminais de modo consistente entre braços. Publique a distribuição por ponta, urgência e coorte.
- **Mercado:** clientes ativos e incrementais, volume primário e P2P, taxa de preenchimento com denominador explícito, expiração, tempo de espera, profundidade e concentração de saldo e volume. Reporte a fração atendida por prazo junto com o tempo das ordens preenchidas, para tornar visível o abandono.
- **Preço:** spread efetivo do comprador $(QP+F)/(Qx)-1$ e desvio do vendedor $1-P/x$, com referência registrada na cotação. Publique também os ganhos frente às alternativas individuais, pois preço contra referência e benefício econômico medem coisas diferentes.

**H2 operacional.** No cenário central pré-especificado, a política C produz $\mathbb E[U_C-U_A]>0$ e $\mathbb E[\Pi_C-\Pi_A]\ge0$, em que $U$ agrega a utilidade dos usuários na população latente e $\Pi$ é a margem institucional líquida na mesma janela. Reportar C–B como comparação secundária do valor da otimização.

Calcule uma diferença por par de replicações e estime sua média. Para cada desfecho, um intervalo $t$ pareado tem a forma $\bar D\pm t\,s_D/\sqrt n$. Use intervalos bilaterais de 97,5% para os dois desfechos confirmatórios, dando cobertura conjunta de pelo menos 95% por Bonferroni. Confira a robustez com bootstrap que reamostra **replicações inteiras pareadas**, especialmente quando a margem é assimétrica. Ordens dentro de uma replicação compartilham choques e não constituem réplicas independentes.

- **Sustenta H2** se o limite inferior de utilidade for estritamente positivo e o limite inferior de margem for pelo menos zero.
- **Refuta H2 no cenário avaliado** se o limite superior de utilidade for zero ou menor, ou se o limite superior de margem for negativo.
- **Resultado inconclusivo** nos demais casos. Essa distinção importa quando a margem verdadeira está perto da indiferença.

Na sensibilidade, cruze liquidez, spreads, penalidade, migração, aquisição e custo, incluindo interações como alta canibalização com baixa liquidez. Mostre onde muda o sinal de $\Delta\Pi$ e onde deixa de existir tarifa viável. Reavalie a **mesma política congelada** nos estresses para medir robustez. Se também recalibrar uma tarifa para cada estresse, identifique-a como outra política. Publique configuração, sementes, versão, CSV por replicação, critérios de escolha e intervalos. Os intervalos quantificam incerteza de Monte Carlo dentro do modelo. [SPEC.md, Digital Twin](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:177>) [SPEC.md, plano experimental](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:228>)

## 7. Modelo formal $M=(S,A,F,I)$

Escreva $F_M$ para a função de transição, distinguindo-a da tarifa $F$. Em $S$, inclua saldos $b_{a,h}$ por ativo e carteira, supply $L_a$, allowances, travas, credenciais, papéis, política, pausa e tempo de bloco $t$. Para a extensão de mercado e lastro, acrescente ordens, consumo de nonces, reservas atestadas e estado efetivo de emissão. Em $A$, inclua transferências, emissão, queima, aprovações, mudanças administrativas e de credencial, avanço do relógio e, quando implementadas, liquidação e atualização de reservas.

Uma **invariante de estado** vale na inicialização e após toda transição alcançável. Uma **propriedade de transição** relaciona pré-estado, ação e pós-estado. Pode-se representá-la como invariante de um modelo ampliado com histórico ou variáveis auxiliares. A elegibilidade no instante da execução é desse segundo tipo. [SPEC.md, §§ 3.1–3.3](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:48>)

| Propriedade da SPEC | Classificação e condição |
|---|---|
| **Conservação** | Indutiva. Para cada ativo, $\sum_h b_{a,h}=L_a$, com saldos não negativos. Se o modelo registra emissão e queima acumuladas, $L_a=L_{a,0}+\mathrm{Emitido}_a-\mathrm{Queimado}_a$. |
| **Autorização** | Guarda de transferência comum para as duas pontas e de emissão para o destinatário. “Todo titular está sempre autorizado” falha quando uma credencial expira ou é revogada com saldo positivo. |
| **Carência** | Guarda de saída comum, acompanhada da invariante de que uma trava **ativa** nunca excede o saldo. A alegação sobre toda saída precisa incluir a exceção de queima administrativa. |
| **Concentração** | Guarda sobre entrada positiva por carteira. Um teto global em todos os estados seria indutivo com teto fixo e estado inicial válido, ou com uma regra de atualização que preserve essa propriedade. A atualização atual pode reduzir o teto abaixo de saldos existentes. |
| **Jurisdição** | Guarda no instante da ação, usando grupo da credencial e máscara permitida pelo token. O registro atual guarda uma credencial por endereço. Cada ativo filtra seu conjunto de grupos. |
| **Lastro** | Propriedade de cada emissão e condição efetiva de habilitação dependente de validade e cobertura. A cobertura global pode cair por evento externo. O gancho de emissão da moeda atualmente não impõe lastro. |
| **Atomicidade** | Propriedade da futura liquidação. Em sucesso, entrega, pagamento, tarifa e estado da ordem mudam juntos. Se uma perna falhar, o estado financeiro e o consumo da ordem revertem. |
| **Replay** | Invariante proposta para ordem integral. O identificador fica disponível, consumido ou cancelado. Consumo e cancelamento são terminais. A prova depende do domínio de assinatura e da transição única de execução. |
| **Governança** | Controle de papel nas ações administrativas e invariante estrutural da política, com máscara não vazia e duração de trava limitada. Monotonicidade ilimitada da versão requer fortalecimento, pois o contador `uint32` é incrementado em bloco `unchecked`. |
| **Privacidade** | Propriedade do esquema de dados e dos fluxos controlados. O registro publica endereço, grupo e validade. Preservar ausência de PII nas entradas e eventos do produto exige controlar a geração dos payloads e os vínculos off-chain. A garantia sobre toda calldata pública é forte demais, pois terceiros podem publicar bytes arbitrários. |

### Esboço de preservação das quatro guardas atuais

**Base e conservação.** Na implantação os saldos e locks começam zerados, e a política inicial passa pela validação administrativa. Em transferência entre carteiras distintas, subtrai-se $q$ do remetente e soma-se $q$ ao destinatário. Em autotransferência, o saldo final é igual ao inicial. Na emissão, saldo destinatário e supply aumentam em $q$. Na queima, saldo de origem e supply diminuem em $q$. Aprovação, relógio, política e credenciais não alteram essa soma. Sob a semântica ERC-20 usada pelos contratos, transferência comum, `transferFrom` e emissão chegam a `_update`, que aplica `_check` antes da movimentação. Uma reversão deixa o estado financeiro anterior, incluindo allowance que teria sido consumida na chamada revertida. [CompliantToken.sol, ponto comum de movimentação](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:246>)

1. **Carteira aprovada.** `isVerified(h)` exige credencial ativa e `expiresAt > block.timestamp`. Para transferência bem-sucedida, `_check` verifica remetente e destinatário no pré-estado de execução. Para emissão verifica o destinatário. Como um avanço de relógio ou uma revogação não altera saldos, a proposição preservada é sobre **cada movimentação bem-sucedida**. Contraexemplo à proposição sobre todos os titulares: uma carteira com saldo continua com esse saldo quando chega exatamente a `expiresAt`. [IdentityRegistry.sol, validade e revogação](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/IdentityRegistry.sol:36>)

2. **Jurisdição.** `_groupAllowed` testa se o bit do grupo da carteira está ativo na máscara da política. A transferência verifica os dois bits correspondentes e a emissão verifica o do destinatário. Alterar a máscara ou o grupo pode tornar um titular inelegível para a transferência seguinte. Registre o grupo e a máscara do instante da ação como testemunhas da propriedade. A credencial de grupo é um sinal de elegibilidade, cujo significado depende do vínculo administrativo off-chain. [CompliantToken.sol, elegibilidade](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:191>)

3. **Carência.** Seja $\ell_h$ a quantidade bruta registrada na trava. Quando a trava está ativa, prove por indução $\ell_h\le b_h$. Na saída comum, a guarda exige $q\le b_h-\ell_h$, logo $b'_h=b_h-q\ge\ell_h$. Uma entrada comum só aumenta o saldo. Emissão com carência soma a nova quantidade à trava ainda ativa ou reinicia uma trava vencida, e usa o maior prazo aplicável. Emissão sem carência deixa a trava existente como estava. Na queima administrativa, a trava é limitada ao novo saldo. O relógio só desativa travas à medida que avança. Uma trava **expirada** pode guardar quantidade bruta maior que o saldo após uma saída, sem restringir o saldo desbloqueado. É por isso que a invariante sobre o valor bruto deve ser condicionada à atividade da trava. [CompliantToken.sol, saldo desbloqueado](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:111>) [CompliantToken.sol, atualização e prazos](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:246>)

4. **Concentração.** Para teto $C>0$, entrada positiva $q$ e carteiras distintas, a guarda exige $q\le C$ e $b_{\rm to}\le C-q$. Assim, $b'_{\rm to}=b_{\rm to}+q\le C$. A emissão usa o mesmo teste. Autotransferência e quantidade zero não aumentam a posição. A queima a reduz. Contraexemplo ao teto global com política mutável: saldo 80 sob teto 100, seguido de alteração administrativa para 60. O saldo continua 80. Para o MVP, recomendo declarar a política como **teto de entrada por carteira**, com posições acima do novo teto impedidas de receber entradas positivas. Para prometer um teto sobre todos os estados, seria preciso restringir a ativação do novo teto ou definir formalmente um regime de regularização. [CompliantToken.sol, atualização de política](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:182>) [CompliantToken.sol, teste do teto](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:218>)

**Escopo do resgate.** A descrição de `RestrictedShare` diz que as quatro guardas valem em qualquer movimentação. O contraexemplo é `redeem` por um agente com `REDEEMER_ROLE` sobre uma carteira revogada, inclusive com unidades travadas. No caminho de queima, `_update` desvia antes de `_check`, inclusive quando o token está pausado. O caminho atual queima saldo e ajusta a trava. O pagamento de BRL e a autorização econômica do cliente exigem regras próprias no fluxo de resgate. A pré-validação também é uma leitura em um estado específico. Uma mudança de estado entre consulta e execução pode alterar o resultado. [RestrictedShare.sol](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/RestrictedShare.sol:6>) [CompliantToken.sol, resgate](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/CompliantToken.sol:154>)

**Lastro e tempo.** Na extensão proposta, cada emissão deve checar no instante da execução a validade e a sequência da atestação e $R_c\ge k_c(L_c+q)$, em unidades da própria moeda. Para $R=100.000$, $L=95.000$ e $k=1$, $q=5.000$ passa na cobertura e $q=5.001$ falha. Se $R$ cair para 90.000, aceite a informação do déficit e bloqueie novas emissões. O modo efetivo precisa refletir também o vencimento por avanço do relógio. Se houver pagamentos de reserva após a última atestação, deduza as saídas conhecidas da reserva disponível ou exija atualização antes de emitir. Uma assinatura atesta a origem da informação. No protótipo, o custodiante e a reserva são fictícios. O `TokenizedCurrency` atual não sobrescreve `_beforeIssue`. [SPEC.md, § 5](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:141>) [TokenizedCurrency.sol](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/contracts/src/TokenizedCurrency.sol:7>)

Para produzir evidência da § 10, o roteiro é verificar a base, enumerar as transições e testar as fronteiras que distinguem estado e guarda. Inclua expiração no segundo exato, revogação com saldo, baixa de teto, queima administrativa durante pausa, falha da segunda perna da liquidação e duas emissões concorrendo pela mesma cobertura, estas duas últimas quando existirem. Este documento contém um esboço de prova sobre o modelo e a leitura das fontes. A alegação de verificação automatizada depende dos relatórios correspondentes. [SPEC.md, § 10](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:222>)

## 8. Recomendações concretas de implementação

### Módulo `economics/`

| Função proposta | Entradas e saídas |
|---|---|
| `primary_quote(q, reference, policy, as_of)` | Retorna referência, compra total, recompra bruta, base da penalidade, penalidade, resgate líquido e executabilidade. |
| `seller_reservation(q, alternatives, horizon, hedge)` | Compara resgate, manutenção e venda futura. Retorna alternativa selecionada, valor presente ou equivalente certo, hipótese de hedge e componentes. |
| `feasible_region(buyer_cap, seller_floor, fee, money_grid)` | Retorna limites contínuos e intervalo de principais executáveis em centavos, com códigos para indiferença, intervalo vazio e falta de valor na grade. |
| `incremental_margin(fee, costs, displaced_legs, new_contribution)` | Retorna margem incremental, tarifa de indiferença e decomposição. Aceita margens por ponta ou uma expectativa de carteira explicitamente identificada. |
| `nash_three_party(...)` e `bilateral_price(...)` | Retornam principal, tarifa, ganhos, pesos, restrições ativas e motivo de inviabilidade. Usar a solução fechada para lote fixo e termos afins. |
| `select_fee(candidate_grid, selection_seeds, margin_rule)` | Compara regras de tarifa no conjunto de seleção e retorna política versionada, critério aplicado e fronteira utilidade–margem. A avaliação usa sementes próprias. |
| `simulate(config, policy, random_inputs)` e `compare_paired(results)` | Executam a trajetória e retornam contabilidade, eventos, identificação de coorte, métricas por replicação, diferenças pareadas e intervalos. |

**Parâmetros e valores executáveis.** Versionar referência e timestamp, spreads, base e gatilho da penalidade, parâmetros de horizonte e desconto, tabela de tarifas, custos, pesos, validade, escala e regra de arredondamento. Use inteiros nas unidades mínimas que serão assinadas e liquidadas. Para ganho estrito, calcule o menor principal em centavos acima do piso do vendedor e o maior abaixo do teto do comprador já líquido da tarifa. Se o mínimo exceder o máximo, devolva inviabilidade. Derive o preço unitário exibido do principal e da quantidade executáveis. A memória de cálculo e a ordem assinada precisam concordar no centavo.

**Liquidação e explicações.** Vincule a proposta ao principal, tarifa, quantidade, beneficiários, validade e versões aplicáveis. Na execução, revalide estado, elegibilidade, saldo, allowance e ordem. Faça a entrega do ativo, o repasse ao vendedor e a cobrança da tarifa na mesma transação, revertendo se qualquer etapa falhar. A IA consome a saída estruturada do motor e explica códigos determinísticos. [SPEC.md, §§ 4.3 e 7](<C:/Users/Joao Victor/.openclaw/glina-nexus-workspace/SPEC.md:133>)

### Memória de cálculo na tela

Antes da assinatura, mostre a moeda e a quantidade, a cotação de referência com fonte e horário, as duas cotações primárias e seus spreads, a base e o valor da penalidade, e o valor presente quando o usuário estiver comparando com uma saída futura. Mostre em destaque **quanto o comprador paga**, **quanto o vendedor recebe** e **quanto a instituição cobra**. Inclua o ganho frente à alternativa selecionada, a validade da proposta e a regra de arredondamento. Ao usuário, exponha apenas a informação necessária sobre sua própria alternativa e os termos compartilhados da proposta.

Na visão de gestão, mostre a tarifa bruta junto com custo variável, margem primária deslocada, contribuição incremental de clientes, custo fixo e intervalo estimado para a margem. No Digital Twin, associe cada gráfico à configuração fictícia, ao número de replicações e à diferença pareada. Nos estados sem execução, diferencie falta de contraparte, ausência de faixa econômica, prazo vencido e falha de guarda. A interface consegue assim explicar tanto um preço recomendado quanto o motivo concreto de não haver negociação.

## Resumo para o pitch

O Glina Nexus usa as alternativas do comprador e do vendedor para calcular a faixa de preço em que ambos ganham. No exemplo fictício de 100 EUR, o comprador economiza R$ 29,15, o vendedor ganha R$ 34,00 e a instituição cobra R$ 5,85 brutos. A margem institucional depende de quantas compras e resgates o P2P desloca e de quais novos negócios ele gera. A proposta é publicar a tarifa antes da negociação e deixar as partes barganharem dentro de uma faixa verificável. O Digital Twin compara três políticas com as mesmas condições iniciais e choques, medindo utilidade, liquidez e margem contra o cenário sem P2P. Os contratos atuais já verificam elegibilidade, jurisdição, carência e teto por carteira no caminho de movimentação aplicável. A próxima evidência de produto é ligar a memória de cálculo à liquidação atômica e medir em quais cenários a política tarifária sustenta benefício aos usuários e margem à instituição.

## Limitações

Os parâmetros, o horizonte experimental, os pesos, a grade tarifária e a regra de escolha de C são propostas analíticas fictícias. A demanda real, a canibalização, os custos, a formação de expectativas e o valor de novos clientes exigem validação posterior. Os exemplos usam equivalentes certos em BRL e hipóteses explícitas de execução e financiamento. A tarifa ótima muda quando essas condições mudam.

A leitura cobriu a SPEC inteira e os quatro contratos em `contracts/src`. A prova é um esboço condicionado ao modelo e à semântica dos contratos lidos. Mercado, liquidação atômica e lastro continuam como trabalho de implementação nas fontes examinadas. Nenhum arquivo foi alterado.