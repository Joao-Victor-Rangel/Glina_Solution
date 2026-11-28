# Correções da revisão T3

**Dados 100% sintéticos.** Implementação no branch `feat/p1-twin-pareto`, a partir de
`7827c28`. [Revisão do T3](../reviews/review-t3-codex.md)

## Achados e verificação

Os caminhos de código e de testes na tabela são relativos a `economics/`.

| Achado | Arquivos | Solução | Teste ou verificação |
|---|---|---|---|
| Viabilidade de lote, preço e bruto no simulador | `glina_econ/twin/tarifa_contrato.py`, `glina_econ/twin/simulacao.py` | A busca limita o lote a `UINT128_MAX // 100` e o preço a `UINT128_MAX // lote`. A liquidação recalcula e valida quantidade, preço, bruto e tarifa com `cotar` antes de movimentar o livro. O matching usa centavos inteiros na faixa em que a precisão ou os limites numéricos do HiGHS impedem a execução. | `test_busca_de_bruto_respeita_os_limites_uint128`, `test_simulador_bloqueia_par_cujo_bruto_supera_uint128`, `test_simulador_executa_pares_nas_fronteiras_uint128`, `test_toda_execucao_p2p_do_simulador_passa_no_contrato` |
| Filtro global de spreads suprimia um negócio válido | `glina_econ/twin/simulacao.py` | A cotação em centavos decide a viabilidade do par na regra do contrato. O R09 mantém seu filtro histórico. | `test_simulador_aceita_tarifa_sobre_bruto_maior_que_folga_nominal` e comparação integral do R09 |
| Equivalência aritmética e larguras do ABI | `glina_econ/twin/tarifa_contrato.py` | `cotar` rejeita cada operando acima de `uint128` com `AmountTooLarge` na API Python. `bruto` é o helper aritmético para o cálculo com arredondamento e limite do resultado. | `test_cotar_fronteiras_uint128`, com máximo e máximo mais um para quantidade, preço e bruto |
| Bootstrap com todas as réplicas descartadas | `glina_econ/twin/multiobjetivo.py` | Exige contagem inteira positiva e preserva a razão calculada na amostra com IC indisponível quando nenhuma réplica é utilizável. | `test_bootstrap_sem_replicas_validas_preserva_razao_sem_ic` e `test_bootstrap_exige_numero_inteiro_positivo_de_reamostras` |
| Piso da epsilon-restrição para margem negativa | `glina_econ/twin/v2.py`, `research/twin-v2-pareto.md` | Piso `Π(A) − ε · \|Π(A)\|` com a média de A de cada amostra. Uma margem de A igual a zero mantém o piso em zero. | `test_tolerancia_de_margem_negativa_na_calibracao_avaliacao_e_piloto` |
| Arredondamento de parâmetros no JSON web | `glina_econ/twin/v2.py`, `twin/out/v2/web-summary.json` | Preserva os valores da sensibilidade, as tolerâncias e os limites de Q. Mantém duas casas nos indicadores de exibição. | `test_cli_mini_gera_saidas_coerentes` compara parâmetros do JSON com os CSVs. Conferência adicional de todos os valores nos artefatos completos. |
| Leitura do IC, comportamento de Q, escopo e hipóteses | `research/twin-v2-pareto.md`, `docs/reports/t3-twin-pareto.md` | IC de V3 em D cruza zero. As duas altas locais de Q são explícitas. Bloqueios contam candidatos par-período. Os textos delimitam a grade, distinguem médias de trajetórias e registram as hipóteses de admissão, matching e canibalização. | Conferência em `pareto.csv`, `resumo.csv`, `bruto.csv`, `calibracao.csv`, `epsilon.csv`, `condicoes_piloto.csv` e `contrafactual.csv`. Microteste com um comprador e dois vendedores. |

## Antes e depois

| Medida ou caso | Antes | Depois |
|---|---|---|
| Contraexemplo de bruto excedente | 10 EUR no P2P a bruto de `10**39` centavos | 0 EUR no P2P. O par segue para o primário |
| Contraexemplo de spread de venda de 1,99% a 200 bps | 0 EUR no P2P | 100 EUR no P2P, bruto de 980.200 centavos e tarifa de 19.604 centavos |
| Piso com Π(A) = −R$ 100 e tolerância de 10% | −R$ 90 | −R$ 110 |
| Bootstrap esparso da revisão | `IndexError` | `(3.0, None, None)` |
| Volatilidade do cenário de D no JSON | 0,03 (3%) | 0,025 (2,5%), como em `sensibilidade.csv`. ΔΠ de −R$ 1.996,24 |
| IC de Δ(Π + V) de V3 em D | Texto: [−R$ 110,30; +R$ 36,22] | Texto e `pareto.csv`: [−R$ 110,28; +R$ 36,24], média de −R$ 37,02 |
| Aumentos locais de Q em avaliação | Texto descrevia Q decrescente | 4.346,56 → 4.349,38 EUR (5 → 10 bps) e 4.336,72 → 4.337,34 EUR (40 → 50 bps), conforme `resumo.csv` |
| Contador de bloqueios | 40 interpretados como negócios potenciais perdidos | 40 ocorrências par-período (8 em calibração, 32 em avaliação), conforme `bruto.csv` |
| Escala da margem de A | Cerca de R$ 14,6 rotulados por ponta atendida | R$ 14,6 por ponta esperada. R$ 14,79 por ponta atendida, com média de 197,95 pontas atendidas, derivadas dos custos de A no `bruto.csv` |

Os dez CSVs, os quatro SVGs e a configuração resolvida são idênticos aos artefatos anteriores.
A diferença nos artefatos gerados ficou em `web-summary.json`.

D foi T200, ΔΠ ficou em −R$ 2.003,55 e ΔU em +R$ 2.732,24
(`resumo.csv`). O break-even de D por novo atendido foi R$ 58,00 (`breakeven.csv`) e o limiar
de piloto sem perda em calibração foi R$ 59,34 (`condicoes_piloto.csv`).

## Comandos e saídas reais

Todos os comandos partiram de `economics/` no PowerShell. O executável da `.venv` respondeu
com este erro:

```text
No Python at '"C:\Users\Joao Victor\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\python.exe'
```

Usei o Python local 3.12.14 do runtime do Codex com NumPy 2.5.5, SciPy 1.18.1 e pytest 9.2.0
da própria `.venv`.

```powershell
$python = 'C:/Users/Joao Victor/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
$env:PYTHONPATH = (Resolve-Path .venv/Lib/site-packages).Path
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$tmp = Join-Path $env:TEMP 'codex-fix-t3'
```

### Pytest

```powershell
& $python -m pytest --basetemp (Join-Path $tmp 'pytest') -p no:cacheprovider
```

```text
........................................................................ [ 31%]
........................................................................ [ 62%]
........................................................................ [ 93%]
..............                                                           [100%]
230 passed in 25.04s
```

### R09

```powershell
& $python -m glina_econ.twin --config twin/config_default.json --out (Join-Path $tmp 'v1')
& $python (Join-Path $tmp 'comparar.py') (Join-Path $tmp 'v1') twin/out/default
& $python (Join-Path $tmp 'comparar.py') (Join-Path $tmp 'r09-antes') twin/out/default
```

```text
Dados 100% sintéticos. Tarifa C calibrada: 12.0000% com 8 sementes.
Dados 100% sintéticos. 48 linhas de avaliação central gravadas em C:\Users\JOAOVI~1\AppData\Local\Temp\codex-fix-t3\v1. Tempo total: 167.24 s.
6/6 arquivos identicos byte a byte
6/6 arquivos identicos byte a byte
```

A segunda comparação usou a cópia dos artefatos versionados feita antes da regeneração.
O script compara o conjunto de caminhos relativos e os bytes de cada arquivo.

### v2

```powershell
& $python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2
& $python -m glina_econ.twin.v2 --config twin/config_v2.json --out (Join-Path $tmp 'v2')
& $python (Join-Path $tmp 'comparar.py') (Join-Path $tmp 'v2') twin/out/v2
& $python (Join-Path $tmp 'comparar.py') (Join-Path $tmp 'v2-antes') twin/out/v2 --relatar-diferencas
& $python (Join-Path $tmp 'conferir_web.py')
```

```text
Dados 100% sintéticos. Cenário central: 2528 trajetórias-política em 185.1 s.
Sensibilidade: 100 linhas. D = T200. Tempo acumulado: 534.5 s.
Dados 100% sintéticos. Resultados em twin\out\v2. Tempo total: 534.7 s.
Dados 100% sintéticos. Cenário central: 2528 trajetórias-política em 198.9 s.
Sensibilidade: 100 linhas. D = T200. Tempo acumulado: 532.9 s.
Dados 100% sintéticos. Resultados em C:\Users\JOAOVI~1\AppData\Local\Temp\codex-fix-t3\v2. Tempo total: 533.1 s.
16/16 arquivos identicos byte a byte
15/16 arquivos identicos byte a byte
Conteudo diferente: web-summary.json
20 parametros de sensibilidade do JSON conferidos contra o CSV
60 parametros de epsilon conferidos contra o CSV
12 parametros de condicoes_piloto conferidos contra o CSV
```

A comparação entre as duas execuções cobre os CSVs, JSONs e SVGs e valida os SVGs como XML.

## Pendências

Revisão das correções, nova execução e commit pelo Claude, conforme combinado.
A equivalência desta rodada foi verificada pelos testes Python e pela leitura do Solidity.
