# Implementação R09 — Digital Twin

**Dados 100% sintéticos.** Implementação pelo Codex. A revisão adversarial do Claude
acontece em etapa posterior.

## Entregáveis

| Caminho | Conteúdo |
|---|---|
| `economics/glina_econ/twin/` | Configuração, geração de entradas comuns, simulador, contabilidade, calibração, resumos e CLI. |
| `economics/tests/test_twin.py` | Testes de determinismo, sementes comuns, conservação, ganho estrito, migração, entrada, expiração, casos de borda, calibração e CSVs. |
| `economics/twin/config_default.json` | Parâmetros, grade, sementes, sensibilidade e estresses. |
| `economics/twin/out/default/` | Configuração efetiva, grade de calibração, bruto central e resumos pareados. |
| `research/twin-resultados.md` | Hipóteses, parâmetros, método, resultados e interpretação. |
| `economics/README.md` e `.gitignore` | Instruções de execução e exceção para publicar a saída padrão. |

## Decisões e hipóteses

- As trajetórias compartilham as chegadas latentes e a série cambial entre braços. A
  semente identifica a réplica. As carteiras recebem saldo inicial dentro do universo
  contábil comum, incluindo as dos candidatos que ficarão de fora.
- Cada oportunidade é de lote inteiro nos dois lados. As reservas em centavos
  determinam a elegibilidade antes do solver. O preço bilateral é ajustado para o
  centavo mais próximo do preço teórico dentro do intervalo estrito. O ganho
  institucional é avaliado na carteira do período experimental, com tarifa e custos
  efetivos, inclusive quando um negócio desloca uma margem maior que a tarifa.
- O estoque do atacado é pré-financiado para absorver o máximo necessário de
  compras e vendas da trajetória. Pagamentos de custos vão a uma conta de serviços.
  Cada liquidação aplica em conjunto as variações com saldos finais não negativos.
  A soma contábil de BRL e EUR é conferida após cada período. A margem calculada
  por operação coincide com a variação do saldo de BRL da instituição.
- A grade admite uma tarifa tão alta que o P2P se torna economicamente inviável.
  Se a tarifa excede a maior folga bilateral possível, todas as ordens de base vão
  direto ao primário. Esse limite evita criar espera por uma proposta inviável.
  Em empate de margem, a calibração prefere a menor tarifa. O valor de C é
  congelado nas sensibilidades e nos estresses.
- O lucro do atacado, juros, custos fixos, custo de captação, riscos de contraparte,
  guardas on-chain e estoques recorrentes ficam fora do modelo. Empates de matching
  seguem a solução devolvida pelo HiGHS para a ordem de entrada das ofertas.

## Achado no R04

Com lote fictício de 1 EUR, a chamada abaixo devolve preço sugerido de
`6.0` com `piso=float(5.8)`. Com `piso=Decimal("5.8")`, a validação e o
solver aceitam a ordem e a montagem do resultado falha ao somar o piso com
um `float`. A anotação pública de `preco_min` já declara `float`. O Twin respeita
esse tipo na chamada e executa a barganha e a liquidação em centavos. Os módulos
R04 permanecem com o código original.

```python
from decimal import Decimal
from glina_econ.matching import OfertaCompra, OfertaVenda, casar_ofertas

for piso in (5.8, Decimal("5.8")):
    resultado = casar_ofertas(
        [OfertaCompra("b", 1, 6.2)], [OfertaVenda("v", 1, piso)], modo="mvp"
    )
    print(resultado.casamentos[0].preco_sugerido)
```

```text
6.0
TypeError: unsupported operand type(s) for +: 'decimal.Decimal' and 'float'
```

## Ambiente e execução

Checkout-base `5c2b967`. Ambiente observado no comando de verificação:

```text
Python 3.12.14 NumPy 2.5.5 SciPy 1.18.1 pytest 9.2.0
matplotlib: None
```

O `pyvenv.cfg` local apontava para uma instalação do Python da Microsoft Store
indisponível ao processo. A saída direta do executável foi:

```text
No Python at '"C:\Users\Joao Victor\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\python.exe'
```

Para executar a própria venv e suas dependências já instaladas, apontei seu
`pyvenv.cfg` temporariamente para o Python 3.12 local do Codex. Os comandos
efetivos, a partir da raiz do repositório, foram:

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Resolve-Path economics).Path
$cfg = Join-Path (Get-Location).Path 'economics/.venv/pyvenv.cfg'
$original = [IO.File]::ReadAllBytes($cfg)
$rt = 'C:\Users\Joao Victor\.cache\codex-runtimes\codex-primary-runtime\dependencies\python'
try {
    [IO.File]::WriteAllText($cfg, "home = $rt`r`ninclude-system-site-packages = false`r`nversion = 3.12.14`r`n")
    economics\.venv\Scripts\python -m glina_econ.twin --config economics/twin/config_default.json --out economics/twin/out/default
    economics\.venv\Scripts\python -m pytest
} finally {
    [IO.File]::WriteAllBytes($cfg, $original)
}
```

O executável, as dependências e o código do R04 vieram das instalações e arquivos
locais. O ajuste do ambiente foi revertido ao fim da execução.

## Saídas da execução

O ensaio preliminar usou janela e amostras maiores. Reduzi ambos para que a
configuração padrão coubesse no limite de tempo. A execução final produziu:

```text
Dados 100% sintéticos. Tarifa C calibrada: 12.0000% com 8 sementes.
Dados 100% sintéticos. 48 linhas de avaliação central gravadas em economics\twin\out\default. Tempo total: 112.90 s.
```

A conferência dos CSVs verificou a configuração efetiva, a tarifa vencedora e
congelada, a igualdade das contagens latentes entre braços, a identidade de margem
e a decomposição das entradas. Saída da conferência:

```text
Dados 100% sinteticos. Linhas em bruto, resumo, calibracao, sensibilidade e estresse: 48 75 7 750 150
```

Saída integral de `economics\.venv\Scripts\python -m pytest`:

```text
============================= test session starts =============================
platform win32 -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\Joao Victor\.openclaw\glina-r09
collected 142 items

economics\tests\test_bargaining.py ..................................... [ 26%]
..................                                                       [ 38%]
economics\tests\test_discount.py ..........................              [ 57%]
economics\tests\test_matching.py .................                       [ 69%]
economics\tests\test_pricing.py ...............................          [ 90%]
economics\tests\test_twin.py .............                               [100%]

============================ 142 passed in 19.98s =============================
```

## Decisões humanas

- Definir se a política deve maximizar margem mesmo quando elimina o P2P ou se
  deve exigir liquidez mínima e ganho de utilidade com uma margem-alvo.
- Validar quanto da penalidade a instituição retém e se há custos fixos, de
  aquisição, de capital ou de hedge a incluir na comparação.
- Decidir se a estimativa de aquisição deve depender da probabilidade de execução
  ou de medir comportamento observado. Definir a unidade de concentração quando
  um cliente puder controlar múltiplas carteiras ou negociar repetidamente.
