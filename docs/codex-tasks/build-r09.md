# Tarefa de implementacao para o Codex: R09 Digital Twin (simulacao economica)

Voce e o IMPLEMENTADOR desta rodada. O Claude fara a revisao adversarial depois. Leia antes: `SPEC.md` (secoes 6.1 a 6.4, 10.2, 13 e 14), `economics/README.md`, `economics/glina_econ/*.py` (pacote R04 ja revisado), `research/codex-analise-economica.md` e `docs/reviews/round-r04.md`.

## Regras

- Trabalhe so dentro deste repositorio. Nao rode `git commit`, `git push`, nem altere branches. Nao use rede (dependencias ja instaladas em `economics/.venv`, Python 3.12, numpy, scipy, pytest).
- Nao altere o comportamento publico do pacote R04 (`pricing`, `discount`, `bargaining`, `matching`); pode importar e reutilizar. Se achar bug no R04, NAO corrija: descreva com contraexemplo no relatorio.
- Nao invente resultados. Todo numero citado no relatorio tem de sair de um comando que voce rodou, com a saida real.
- Textos para o usuario em portugues. Dados 100% sinteticos; diga isso em todo resultado.

## O que construir

1. `economics/glina_econ/twin.py` (ou subpacote `glina_econ/twin/`): simulador de agentes heterogeneos conforme SPEC 6.4.
   - Investidores com chegada (Poisson), necessidade de cambio (comprar ou vender EUR contra BRL), quantidade, horizonte, penalidade de recompra/saida antecipada, preferencia de preco e paciencia (tempo de espera maximo).
   - Taxa de cambio com volatilidade (passeio aleatorio log-normal por periodo, parametrizavel).
   - Canal primario: a instituicao compra/vende com spread e penalidade (convencoes do exemplo 6.1 e de `glina_econ.pricing`).
   - Tres cenarios com os MESMOS numeros aleatorios (sementes comuns): A = sem P2P (tudo no primario); B = P2P com tarifa fixa; C = P2P com tarifa escolhida por otimizacao.
   - Em C, escolha a tarifa por grade (ou otimizacao simples) maximizando a margem liquida esperada da instituicao em sementes de CALIBRACAO separadas das sementes de AVALIACAO (evitar sobreajuste). Registre a tarifa escolhida.
   - Casamento P2P por periodo usando `glina_econ.matching` em modo MVP (ofertas inteiras) e preco bilateral coerente com `glina_econ.bargaining` (ganho estrito de cada lado, como decidido no R04). Quem nao casa espera ate a paciencia e depois vai ao primario.
   - Clientes: separar (a) clientes novos que so entram porque existe P2P (demanda nova, parametro de elasticidade ao custo efetivo), (b) migracao de quem antes usaria o primario, (c) quem sai.
   - Metricas por cenario e semente: margem liquida da instituicao, receita primaria, receita de tarifa, novos clientes, volume P2P e primario, taxa de preenchimento, tempo medio de espera, spread efetivo pago, beneficio medio por participante, concentracao (HHI do volume por carteira).
   - Conservacao: dinheiro e moeda nao podem ser criados nem destruidos na simulacao (afira em cada passo).
2. CLI: `python -m glina_econ.twin --config <json> --out <dir>` gravando: `config.json` usado, CSV bruto (uma linha por cenario x semente), CSV de resumo com media, desvio e intervalo de 95% das DIFERENCAS PAREADAS (B-A, C-A, C-B), CSV de sensibilidade (variar um parametro por vez: tarifa fixa, volatilidade, elasticidade de novos clientes, penalidade, taxa de chegada) e cenarios de estresse (volatilidade alta, liquidez baixa de um lado). Graficos opcionais (so se matplotlib ja estiver instalado; nao instale).
3. Configuracao padrao em `economics/twin/config_default.json`, rodando em menos de 3 minutos neste notebook (8 GB RAM). Uma configuracao maior (`config_full.json`, meta de 1000 cenarios) pode existir, mas nao e obrigatorio roda-la.
4. Rode a configuracao padrao e grave a saida em `economics/twin/out/default/`. Escreva `research/twin-resultados.md` com: hipoteses, parametros, como rodar, tabela principal (diferencas pareadas com IC), sensibilidade, estresse e limitacoes. NAO force a conclusao de que C vence; se C perde em algum regime, diga.
5. Testes em `economics/tests/test_twin.py`: determinismo com mesma semente; A tem volume P2P zero; sementes comuns (mesmas chegadas em A, B, C); conservacao; tarifa C escolhida nas sementes de calibracao e nao nas de avaliacao; com tarifa altissima, B se aproxima de A; nenhum acordo P2P com ganho nao estrito; casos de borda (zero chegadas, um lado so).

## Entrega

- Rode `economics\.venv\Scripts\python -m pytest` (a suite inteira, inclusive os 129 testes do R04) e cole a saida real no relatorio.
- Escreva `docs/reviews/build-r09.md`: arquivos criados, decisoes de modelagem e hipoteses, comandos e saidas, limitacoes, pontos que pedem decisao humana.
- Atualize `economics/README.md` com uma secao curta do Digital Twin.
- Sua mensagem final: resumo do que fez e o resultado do pytest.
