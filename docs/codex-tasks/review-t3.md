# Revisão independente para o Codex: T3, Digital Twin v2 (tarifa do contrato e Pareto)

Você é o **revisor** desta rodada. O Claude implementou; sua tarefa é verificar, de forma
independente e **somente leitura**, se o código, os testes, as saídas e o texto estão corretos e
coerentes entre si. Branch: `feat/p1-twin-pareto` (base `origin/main` em `4ef65d1`).

## Regras

- Não edite arquivos versionados, não rode `git commit`, `git push`, `git checkout` de outro
  branch nem `git stash`. Não use rede nem serviços pagos. Não instale pacotes.
- Pode rodar comandos que só leem o repositório ou escrevem em pasta temporária fora dele
  (pytest com `--basetemp` temporário, o experimento com `--out` temporário).
- Todo número que você citar deve vir de um comando que você rodou, com a saída real.
- Dados 100% sintéticos. Não trate nenhum resultado como dado da Glina.
- Escreva o relatório em português em `docs/reviews/review-t3-codex.md` (arquivo novo, não
  versionado por você; o humano decide se entra no repositório). Se não puder criar o arquivo,
  devolva o relatório na mensagem final.

## Leia antes

- `contracts/src/SecondaryMarket.sol` (funções `_gross`, `_fee`, `_checkEffectiveFee`,
  `setFeeBps`, `submitProposal`, `acceptProposal`) e `contracts/test/Market.t.sol` (testes
  `test_Fee_*`, `test_SpecExample_HappyPath`, `testFuzz_SettlementConservesBothTokens`).
- `research/twin-resultados.md` (R09 original) e `research/twin-v2-pareto.md` (este trabalho).
- `economics/glina_econ/twin/`: `tarifa_contrato.py`, `simulacao.py` (mudanças em
  `simular(..., tarifa_bps=...)`, `_casamentos`, `_liquidar_p2p_contrato`,
  `_bloqueados_pelo_contrato`, `marcar_migracoes`), `multiobjetivo.py`, `v2.py`, `graficos.py`.
- `economics/twin/config_v2.json`, `economics/twin/out/v2/*` e os testes
  `economics/tests/test_tarifa_contrato.py` e `economics/tests/test_twin_v2.py`.
- `docs/reports/t3-twin-pareto.md` (relatório do implementador).

## Comandos sugeridos (a partir de `economics/`, PowerShell)

```powershell
.venv\Scripts\python -m pytest --basetemp $env:TEMP\t3-review-pytest -p no:cacheprovider
.venv\Scripts\python -m glina_econ.twin --config twin/config_default.json --out $env:TEMP\t3-v1
.venv\Scripts\python -m glina_econ.twin.v2 --config twin/config_v2.json --out $env:TEMP\t3-v2
```

O segundo comando deve reproduzir `twin/out/default/` byte a byte (compare com `fc /b` ou
`Get-FileHash`). O terceiro leva cerca de 6 minutos com 8 processos e deve reproduzir os CSVs e o
JSON de `twin/out/v2/` (os SVG também, salvo diferenças de plataforma).

## Pontos a verificar

1. **Equivalência da tarifa.** `tarifa_contrato.bruto`, `tarifa`, `checar_tarifa_efetiva` e
   `cotar` seguem exatamente o Solidity (arredondamento para cima, bps inteiros, teto nominal
   de 200 bps, teto efetivo `fee * 10_000 > gross * 200`, limite `uint128`)? Confira a tabela
   `CASOS_SOLIDITY` contra os testes Solidity citados. Há algum caso de fronteira que falte
   (bruto 49/50/51, bps 0/1/199/200, valores grandes)?
2. **Malha de preço.** O simulador assume `quantity = 100 * lote` (2 casas) e preço inteiro em
   centavos por unidade, logo `gross = lote * preço`. Isso corresponde a `decimals() = 2` dos
   tokens usados no projeto? Se algum ativo tiver outras casas, o que muda?
3. **Inviabilidade.** Uma negociação que o contrato reverteria pode acontecer no simulador?
   Procure caminhos em `_casamentos`/`_liquidar_p2p_contrato` em que o teto do comprador, a
   reserva do vendedor ou o arredondamento deixem passar um bruto não executável ou um ganho
   não estrito. `teto_principal` e `principal_bilateral` estão corretos nas bordas (limite
   negativo, lote maior que o limite, `k_lo > k_hi`)?
4. **Regra original preservada.** Com `tarifa_bps=None`, o comportamento de `simular` é
   idêntico ao do R09? (Rodar o comando original e comparar com `twin/out/default/`.)
5. **Desenho experimental.** Seleção de D e de E só com sementes de calibração; números só
   com sementes de avaliação; mesmas entradas para todas as políticas de uma semente; IC t
   pareado e bootstrap implementados corretamente; n reportado.
6. **Definições.** Π, U, Q, N, N_at e V estão definidos sem ambiguidade? V começa no ciclo 1 e
   evita dupla contagem com Π? O termo de retenção da base conta só o incremento? O
   break-even por admitido e por atendido usa o denominador declarado?
7. **Pareto e epsilon-restrição.** `nao_dominados` e `epsilon_restricao` estão corretos? As
   conclusões (todos os pontos não dominados em V0 a V3; região inviável em V0/V1; D na borda
   de 200 bps) decorrem dos CSVs? Alguma frase sugere ótimo global fora da grade?
8. **Coerência do texto.** Cada número de `research/twin-v2-pareto.md` e de
   `docs/reports/t3-twin-pareto.md` confere com `twin/out/v2/*.csv`? O texto separa ganho do
   usuário de lucro institucional e dado sintético de dado real? O cenário C aparece apenas
   como contrafactual histórico não executável?
9. **Saída para a web.** `web-summary.json` é coerente com `resumo.csv` e `breakeven.csv`, traz
   o aviso de dados sintéticos e mostra os cenários desfavoráveis?
10. **Limitações.** Há hipóteses do modelo que mudariam a conclusão e não estão declaradas?

## Formato do relatório

Para cada ponto: veredito (`ok`, `ressalva` ou `problema`), evidência (arquivo:linha ou saída
de comando) e, quando houver problema, um contraexemplo mínimo reproduzível e a correção
sugerida (sem aplicá-la). Termine com a contagem de testes que você observou, o resultado das
duas comparações de reprodutibilidade e uma lista priorizada do que corrigir antes de qualquer
integração.
