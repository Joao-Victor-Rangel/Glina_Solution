# Revisão independente T3 — Digital Twin v2

Revisei `feat/p1-twin-pareto` no commit `7827c28`, sobre a base `4ef65d1`. Os resultados são **100% sintéticos**. A reprodução integral e o recálculo independente sustentam as conclusões centrais dentro da grade estudada. Antes da integração, recomendo corrigir a admissibilidade aritmética do simulador, o filtro que suprime negócios válidos e o parâmetro alterado no resumo web.

## 1. Equivalência da tarifa — problema

No domínio válido do contrato, o arredondamento de bruto e tarifa é para cima, há bps inteiros até 200 e o teto efetivo é a comparação estrita `fee * 10_000 > gross * 200`. `bruto` limita o resultado a `uint128`. Conferi os sete casos de `CASOS_SOLIDITY` com os testes Solidity. A linha de 101 bps está correta como cálculo, `58.500` de bruto e `591` de tarifa em centavos. No teste de aceite, o `maxFee` continua em `585` e causa `FeeAboveMax`. Também rodei o teste de excesso de bruto e o fuzz de liquidação em Solidity. A matriz Python cobre brutos de 49/50/51 centavos em 0/1/199/200 bps e testa números grandes, mas o fuzz Python usa operandos mais estreitos que a fronteira do ABI.

**Contraexemplo reproduzido.** Em `economics/`, com o Python e as dependências descritos ao fim:

~~~python
from glina_econ.twin import tarifa_contrato as tc

m = tc.UINT128_MAX
print(tc.cotar(m + 1, 1, 0))
print(tc.cotar(1, m + 1, 0))
~~~

Ambas as chamadas devolvem `(3402823669209384634633746074317682115, 0)`. Uma quantidade ou preço acima de `uint128` não cabe na respectiva entrada externa Solidity, ainda que o bruto caiba. Sugiro validar as larguras em `cotar` e testar máximo e máximo mais um separadamente para quantidade, preço e bruto. Convém descrever `bruto` como helper aritmético e delimitar as garantias de `cotar` às checagens que ele efetivamente representa.

Evidência em `contracts/src/SecondaryMarket.sol:215,238,277,323,346–347,563–595`, `contracts/test/Market.t.sol:84,673–778,962,986`, `economics/glina_econ/twin/tarifa_contrato.py:62–114` e `economics/tests/test_tarifa_contrato.py:22–106`.

## 2. Malha de preço — ok

O construtor de `TokenizedCurrency` fixa duas casas, o deployment usa esse tipo para BRL e EUR e o mercado exige duas casas tanto no pagamento como na listagem. Para lote inteiro, `quantity = 100 * lote` e `gross = lote * preço`, com preço em centavos de BRL por unidade. Um ativo de outra precisão seria rejeitado pelo mercado atual. Num mercado que admitisse `d` casas, lotes inteiros representados por `lote * 10**d` manteriam a mesma malha. Lotes fracionários exigiriam trabalhar em unidades mínimas e recalcular a malha com `ceil(quantity * preço / 10**d)`.

Evidência em `contracts/src/TokenizedCurrency.sol:68`, `contracts/src/CompliantToken.sol:111`, `contracts/src/SecondaryMarket.sol:215–220,516–522` e `contracts/ignition/modules/GlinaNexus.ts:26–27`.

## 3. Viabilidade e ganhos estritos — problema

Para valores dentro das larguras do contrato, a reserva de compra perde um centavo antes do cálculo de `teto_principal` e o preço da venda precisa superar a reserva por pelo menos um centavo. O teto tem bruto e tarifa inteiros e a liquidação verifica de novo o teto efetivo. Na execução direta, `teto_principal(1, -1, 0)`, `teto_principal(10, 9, 0)` e `principal_bilateral(10, 20, 10, 0, .5)` retornaram `None`, cobrindo limite negativo, lote acima do limite e `k_lo > k_hi`. Os ganhos estritos referem-se às reservas no instante do casamento. A espera entra depois em U.

**Contraexemplo de liquidação inválida.** `teto_principal(1, m + 1, 0)` retorna `m + 1` e `principal_bilateral(1, m + 2, m, 0, .5)` retorna `(m + 1, 0)`, com `m = tc.UINT128_MAX`. Confirmei também pela entrada normal de `simular` sob contexto Decimal de precisão ampliada. O simulador liquidou um lote de 10 EUR por `10**39` centavos. `cotar`, aplicado à mesma quantidade e preço, levantou `AmountTooLarge`. A liquidação só chama `checar_tarifa_efetiva`. Sugiro limitar `k` desde a busca, validar quantidade e preço e fazer a liquidação passar pela mesma validação de uma cotação antes de mexer no livro.

**Contraexemplo de negociação válida suprimida.** Usei lote de 100 EUR, câmbio de R$ 100, spread de compra zero, spread de venda de 1,99%, tarifa de 200 bps, penalidade e preferências zero. A busca bilateral aceita bruto de 980.200 centavos e tarifa de 19.604, com reservas de 1.000.000 e 980.100. `simular` executa ambos no primário e registra volume P2P zero. O filtro global compara a tarifa sobre o bruto com a folga calculada sobre a referência. Sugiro conservar o filtro no R09 e deixar a viabilidade em centavos decidir o casamento no modo contrato. A regra de entrada dos potenciais merece revisão própria.

~~~python
from decimal import Decimal
from glina_econ.twin import Agente, Config, Entrada, simular
from glina_econ.twin import tarifa_contrato as tc

c = Config(periodos=1, paciencia_max=0, chegada_potencial=0,
           spread_compra=0, spread_venda=.0199, penalidade=0,
           custo_primario_brl=0, custo_p2p_brl=0)
b = Agente('b', 'compra', 100, 1, 0, 1100000, Decimal(0), 0)
v = Agente('s', 'venda', 100, 1, 0, 0, Decimal(0), 0)
e = Entrada(1, (Decimal(100),), ((b, v),))
print(tc.principal_bilateral(100, 1000000, 980100, 200, .5))
print(simular(c, e, tarifa_bps=200).metricas['volume_p2p_eur'])
~~~

Evidência em `economics/glina_econ/twin/tarifa_contrato.py:103–108,126–198`, `economics/glina_econ/twin/simulacao.py:168–261,311–315,352–379` e `contracts/src/SecondaryMarket.sol:583–586`. As guardas de estado e de token seguem fora da simulação, conforme indicado no estudo.

## 4. Regra original — ok

O comando R09 calibrou C em 12% com 8 sementes e gravou 48 linhas centrais. Os seis arquivos de saída foram idênticos, byte a byte, aos arquivos de `economics/twin/out/default/` no checkout. Após normalizar CRLF para LF, bateram também com os blobs Git. O diff da base até o commit para a configuração, os resultados e o texto do R09 ficou vazio.

Evidência no comando R09 e em `economics/glina_econ/twin/simulacao.py:183–220,284–315,442–475`. Li também `research/twin-resultados.md` para conferir a regra histórica.

## 5. Desenho experimental — ressalva

As sementes centrais são disjuntas entre si e das do R09. Observei 32 de calibração, 3.001–3.032, e 64 de avaliação, 4.001–4.064. `rodar_semente` gera uma única entrada por semente e a reutiliza em todas as políticas dessa tarefa. D e as escolhas de E usam calibração. As estimativas de desempenho são da avaliação. `pareto.csv` registra a descrição das duas amostras e `condicoes_piloto.csv` registra limiares calculados na calibração. As variações usam 16 sementes de calibração e 32 de avaliação. Recalculei as 702 linhas de `resumo.csv` com média, desvio amostral e IC t sobre níveis e diferenças por semente. Recalculei as razões de `contrafactual.csv` nas 78 linhas, com reamostras pareadas de sementes e percentis. Todos os valores disponíveis conferiram.

Num caso esparso, `razao_bootstrap([1, 2], [0, 1], reamostras=1, semente=11)` gera somente o par de índices `[0, 0]`, descarta a réplica e levanta `IndexError` ao calcular percentis sobre um vetor vazio. Sugiro validar o número de reamostras e, quando nenhuma for utilizável, devolver a estimativa pontual com IC indisponível. A docstring promete contagem de descartes que a função não fornece. As saídas centrais conferiram e a variação de elasticidade zero apresenta break-even indefinido.

Evidência em `economics/glina_econ/twin/v2.py:89–95,173–204,245–275,306–423,427–472`, `economics/glina_econ/twin/multiobjetivo.py:68–103` e `economics/twin/out/v2/bruto.csv`.

## 6. Definições — ok

Π é a margem líquida do ciclo observado. U usa a reserva inicial de cada ponta, deduz espera e atribui a quem sai apenas o custo de espera já incorrido. Q conta o volume P2P uma vez, com alternativas em bruto BRL e número de negócios. N conta novos admitidos e N_at conta novos executados no P2P ou no primário. A anuidade de V começa em `k = 1`. O termo de base usa a diferença de anuidades com e sem ganho de retenção. As contribuições futuras devem ser líquidas sob a política, como declarado. O break-even divide a perda média pela média do denominador escolhido. Para D, obtive R$ 44,69 por admitido [42,28 a 47,07] e R$ 58,00 por atendido [54,97 a 61,06]. O limiar de piloto de R$ 59,34, por atendido sem perda de margem, vem da calibração.

Evidência em `economics/glina_econ/twin/simulacao.py:317–350,383–441`, `economics/glina_econ/twin/multiobjetivo.py:51–64`, `economics/glina_econ/twin/v2.py:157–169,258–275,381–400`, `economics/twin/out/v2/breakeven.csv` e `economics/twin/out/v2/condicoes_piloto.csv`.

## 7. Pareto e epsilon-restrição — ressalva

Recalculei dominância e seleção a partir do bruto, com os três objetivos maximizados. V0 a V3 têm os 25 pontos não dominados em ambas as amostras para as três medidas de Q. Em V4 a fronteira tem 0 e 5 bps na calibração e 0 e 10 bps na avaliação. Todos os casos de V0/V1 são inviáveis na grade. V2 só é viável com tolerância de 50%, V3 escolhe 70 bps a 10% e V4 escolhe 0 bps em todos os casos. As 24 escolhas viáveis cumprem as restrições também nas médias de avaliação. D maximiza a margem de calibração entre os 24 candidatos P2P, a 200 bps, com R$ 916,62 frente a R$ 2.945,36 em A. A posição na borda é evidência sobre a grade avaliada. As duas amostras, por si, também não identificam a causa da troca entre 5 e 10 bps na fronteira V4.

Para outros modelos, a fórmula multiplicativa da tolerância depende do sinal de Π(A). Com Π(A) = −100, passar de tolerância zero para 10% eleva o piso a −90, excluindo um ponto antes viável de margem −100. Sugiro declarar a exigência de base positiva ou explicitar a tolerância como perda absoluta em relação a A, com a mesma definição na calibração, na avaliação e nas condições de piloto.

Evidência em `economics/glina_econ/twin/multiobjetivo.py:108–130`, `economics/glina_econ/twin/v2.py:230–234,328–400` e `economics/twin/out/v2/{calibracao,pareto,epsilon}.csv`.

## 8. Coerência dos textos — problema

Conferi nas saídas as tabelas centrais de ambos os textos, a calibração, os limiares de piloto, o break-even, as tabelas de retenção, o contrafactual e as linhas de sensibilidade. Margem institucional e utilidade do usuário estão separadas, e os avisos distinguem os dados sintéticos dos reais. C aparece como contrafactual histórico não implantável. No bruto as 64 sementes de avaliação de C coincidem com A em margem, utilidade e volume P2P. As correções abaixo preservam as conclusões centrais.

- **IC de V3 em D.** O `pareto.csv:251` dá Δ(Π + V) de −R$ 37,02 com IC de **−R$ 110,28 a +R$ 36,24**. `research/twin-v2-pareto.md:219` traz −110,30 a +36,22. Atualizar os extremos e dizer que o IC inclui zero. Um intervalo que inclui zero não estabelece equivalência.
- **Q não é monótono.** Em `resumo.csv:59,85`, Q em avaliação vai de **4.346,56 EUR a 5 bps** para **4.349,38 EUR a 10 bps**. Substituir a frase sobre redução de Q ao subir a tarifa por uma comparação entre extremos ou uma tendência com oscilações locais. A dominância foi recalculada e continua correta. Ver `research/twin-v2-pareto.md:196–200`.
- **Pares bloqueados.** Somei **40 ocorrências par-período** nas **2.304 trajetórias-política** do contrato, 8 em calibração e 32 em avaliação, com máxima efetiva de 2%. O contador enumera candidatos antes do matching. No microteste com um comprador e dois vendedores de 1 EUR, câmbio de R$ 0,30, spreads de `1/30`, penalidade de 5%, reservas de 40/10 centavos e tarifa de 1 bp, obtive dois pares bloqueados e zero negócios. Com tarifa zero, o mesmo comprador conclui um negócio. Uma mesma ordem também pode reaparecer em outro período. Trocar “pares que teriam negociado” e atribuições exclusivas ao teto por “ocorrências de pares com preço viável na malha livre, excluídas pela malha por lote ou pelo teto efetivo”. Ver `simulacao.py:248–261`, `research/twin-v2-pareto.md:68–71` e `docs/reports/t3-twin-pareto.md:131–133`.
- **Escopo, amostra e escala.** “Qualquer tarifa executável” deve virar “todas as tarifas testadas na grade”, e a afirmação sobre toda negociação passar por todas as checagens deve limitar-se às regras conferidas. A frase “todo número reportado usa a avaliação” conflita com a própria tabela de piloto. Identificar a escala de R$ 14,6 por ponta como razão pela chegada esperada. Recontando as chegadas atendidas em A, a média foi 197,95 pontas e a razão pela contagem observada foi R$ 14,79. Ver `research/twin-v2-pareto.md:14–20,113–114,132–134,327–337` e `docs/reports/t3-twin-pareto.md:124–133`.

## 9. Saída para a web — problema

Conferi os números publicados das cinco políticas, as 50 métricas com seus ICs, o break-even por atendido e as 24 entradas da grade contra `resumo.csv` e `breakeven.csv`, com o arredondamento do schema. Há aviso explícito de dados sintéticos e de V hipotético. A web mantém as perdas de margem, as 36 restrições inviáveis e a marcação histórica de C.

**Contraexemplo reproduzido.** `sensibilidade.csv:71` registra `volatilidade = 0.025` para D, mas a entrada correspondente de `web-summary.json:1828–1829` publica `valor: 0.03`. A ΔΠ de −R$ 1.996,24 pertence ao cenário de 2,5%, que seria apresentado como 3%. `v2.py:554–559` arredonda o parâmetro junto com as métricas. Sugiro preservar `valor` com precisão integral da configuração e arredondar apenas os indicadores de exibição.

## 10. Limitações — ressalva

O estudo lista sinteticidade, canibalização por construção, V exógeno, independência de ciclos, guardas de contrato omitidas e sensibilidade de um parâmetro por vez. Eu acrescentaria as seguintes hipóteses, que afetam a extrapolação e podem deslocar a fronteira ou os limiares.

- A reserva das pontas de base favorece atendimento imediato em A. Em mercados com alternativas externas e outros padrões de espera, mudar só α ajusta contabilmente a margem deslocada e não refaz reservas, entrada ou execução.
- A entrada de novos clientes usa economia nominal esperada antes de observar liquidez e chance de atendimento. O filtro global usa folga sobre a referência e pode desligar o P2P em faixas de spread estreito. A preferência é uma restrição de participação. O custo de espera é descontado de U após o casamento.
- O solver pondera arestas pelo teto menos a reserva de venda. Para a tarifa sobre o bruto, isso é uma aproximação do excedente realizado após escolher o preço, pois a tarifa pode mudar com o bruto bilateral. A vantagem de um novo ordenamento de arestas ou de uma estratégia com lotes fracionários permanece sem medida.
- A grade e os ICs são descritivos do modelo. As escolhas de E usam médias de calibração, sem requisito de probabilidade de cumprir restrições. Uma fronteira ou ponto viável na média não garante resultado por trajetória.

Evidência em `research/twin-v2-pareto.md:339–357`, `economics/glina_econ/twin/simulacao.py:67–89,168–220,311–349`, `economics/glina_econ/matching.py:195–208` e `economics/glina_econ/twin/v2.py:258–275,350–390`.

## Testes e reprodutibilidade

- **pytest** — `217 passed in 19.16s`. A coleta contou 69 testes em `test_tarifa_contrato.py` e 6 em `test_twin_v2.py`. O executável da `.venv` apontava para um Python da Microsoft Store indisponível. Usei Python local 3.12.14 com as dependências da própria `.venv` via `PYTHONPATH`. Versões observadas de NumPy, SciPy e pytest foram 2.5.5, 1.18.1 e 9.2.0.
- **Solidity** — `50 passing` em `hardhat test solidity test/Market.t.sol`, incluindo `testFuzz_SettlementConservesBothTokens` com 1.000 execuções do fuzz. Usei uma cópia temporária do projeto, as dependências já presentes em `glina-fix1` e o compilador em cache `solc 0.8.28`. Bloqueei conexões no processo Node e mantive cache e arquivos de compilação em pasta temporária.
- **R09** — `6/6` arquivos idênticos byte a byte ao checkout. **v2** — `16/16` idênticos byte a byte, incluindo `10` CSVs, `2` JSONs e `4` SVGs. Sob normalização CRLF → LF, todos também coincidem com os blobs Git. Os quatro SVGs passaram na leitura como XML. A execução v2 apontou 2.528 trajetórias-política, 100 linhas de sensibilidade e D = T200. Os comandos usaram `--out` sob `$env:TEMP\codex-review-t3` e pytest usou `--basetemp` no mesmo local. Não instalei pacotes, não usei rede e não alterei arquivos versionados.

## Prioridade antes da integração

1. Corrigir as larguras e o teto de bruto de ponta a ponta. Separar a disponibilidade do P2P do filtro de spread herdado e cobrir os dois contraexemplos com testes. Depois, rodar o v2 e comparar os resultados centrais e as sensibilidades.
2. Preservar o valor dos parâmetros no JSON web e atualizar o texto quanto ao IC de V3, às oscilações de Q, à interpretação do contador, ao alcance da grade e à origem dos limiares de piloto.
3. Tratar o bootstrap sem réplicas úteis e explicitar o domínio da tolerância de margem. Documentar o efeito das hipóteses de entrada, execução e canibalização na leitura dos cenários.
