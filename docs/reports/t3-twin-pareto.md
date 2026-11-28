# T3: Digital Twin v2 com tarifa do contrato e estudo multiobjetivo

**Dados 100% sintéticos.** Nenhum número aqui vem da Glina ou de clientes reais.

```
Tarefa / requisito: Plano de execução, seção 6 (P1): correção científica do Digital Twin e
  otimização multiobjetivo.
Agente implementador / revisor: Claude Code / Codex (somente leitura, prompt em
  docs/codex-tasks/review-t3.md; ainda não executado).
Branch / commit: feat/p1-twin-pareto, a partir de origin/main 4ef65d1 (hash do commit na
  mensagem de entrega).
Custo externo previsto / realizado: zero / zero. Sem rede, sem serviço pago, sem instalação.
Próximo passo / autorização humana: revisão independente do Codex; decisão humana sobre
  integração (nenhum merge em main foi feito).
```

## O que foi feito e por quê

1. **Equivalência da tarifa com o Solidity.** `economics/glina_econ/twin/tarifa_contrato.py`
   reproduz em inteiros `_gross` (ceil, `uint128`), `_fee` (ceil, bps inteiros, `FeeTooHigh`
   acima de 200) e `_checkEffectiveFee` (`EffectiveFeeTooHigh`). Funções de lote calculam o
   maior bruto executável para um comprador e o bruto bilateral na malha de preços inteiros
   por unidade. Motivo: o R09 cobrava a tarifa como fração do nocional de referência com
   arredondamento meio-par e aceitava 12%, o que o contrato não executa.
2. **Motor reutilizado.** `simular(config, entrada, tarifa_bps=...)` liga a regra do contrato
   ao motor do R09 (mesmo matching, mesma barganha bilateral, mesmo livro com conservação).
   Pares sem bruto executável não são casados; cada liquidação confere de novo o teto efetivo. Com
   `tarifa=` (ou nenhuma tarifa) o comportamento é o original. A marcação de migrações foi
   extraída para `marcar_migracoes` sem mudar o resultado.
3. **Experimento versionado.** `twin/config_v2.json`, saída em `twin/out/v2/`, comando único
   `python -m glina_econ.twin.v2`. Cenários A, B (100 bps no contrato), C histórico (R09 a 12%,
   não executável), `B_r09` (B na regra antiga, para medir a diferença de regra), D (grade de
   24 tarifas de 0 a 200 bps, escolha pela margem de calibração) e E (Pareto e
   epsilon-restrição sobre (Π + V, U, Q), 5 cenários hipotéticos de V, 3 Q_min, 4 tolerâncias
   de margem). F não foi executado: o contrato tem um único `feeBps`, sem segmentação.
4. **Estatística.** Calibração com 32 sementes (3001-3032), avaliação com 64 (4001-4064),
   disjuntas entre si e das do R09; números aleatórios comuns entre as 27 políticas; IC t
   pareado de 95%; break-even por admitido e por atendido com IC bootstrap (2.000 reamostras,
   semente fixa). Contrafactual com α ∈ {1; 0,75; 0,5} e três definições de volume.
   Sensibilidade em 10 parâmetros × 2 valores, D recalibrado em cada variação.
5. **Saídas.** CSVs brutos e de resumo, `pareto.csv`, `epsilon.csv`, `condicoes_piloto.csv`,
   `breakeven.csv`, `contrafactual.csv`, `sensibilidade.csv`, `retencao.csv`,
   `web-summary.json` e quatro SVG. O venv não tem matplotlib e nada foi instalado: os SVG são
   escritos por `graficos.py` com a biblioteca padrão. Não há PNG.
6. **Texto.** `research/twin-v2-pareto.md` (hipóteses, definições, resultados, limitações) e
   uma seção curta em `economics/README.md`. `apps/web`, `README.md`, `docs/task-matrix.md` e
   `docs/review-log.md` não foram tocados. O R09 original (config, CSVs, relatório) não foi
   alterado.

`economics/.gitignore` ganhou a exceção `!/twin/out/v2/`, porque a regra da raiz ignora
`economics/twin/out/*` exceto `default/`.

## Comandos e saídas reais

A partir de `economics/` (Windows; o `.venv` é uma junção para o venv de `glina-fix1`, Python
3.12, numpy 2.5.5, scipy 1.18.1, pytest 9.2.0).

**Testes** (`--basetemp` numa pasta temporária):

```
> .venv\Scripts\python -m pytest --basetemp <tmp>\pt\final -p no:cacheprovider
217 passed in 10.73s
```

Por arquivo: bargaining 55, discount 26, matching 17, pricing 31, twin 13 (142 originais),
`test_tarifa_contrato.py` 69 e `test_twin_v2.py` 6 (75 novos).

**R09 original reproduzido após a mudança no motor:**

```
> .venv\Scripts\python -m glina_econ.twin --config twin/config_default.json --out <tmp>\v1-repro
Dados 100% sintéticos. Tarifa C calibrada: 12.0000% com 8 sementes.
Dados 100% sintéticos. 48 linhas de avaliação central gravadas em ... Tempo total: 71.51 s.
(cmp contra twin/out/default: bruto, calibracao, resumo, sensibilidade, estresse, config
 identical)
```

**Experimento v2** (duas execuções completas, a segunda comparada à primeira):

```
> .venv\Scripts\python -m glina_econ.twin.v2 --config twin/config_v2.json --out twin/out/v2
Dados 100% sintéticos. Cenário central: 2528 trajetórias-política em 114.3 s.
Sensibilidade: 100 linhas. D = T200. Tempo acumulado: 318.3 s.
Dados 100% sintéticos. Resultados em ...\v2b. Tempo total: 318.5 s.
bruto identical ... retencao identical, web identical
```

**Varredura de segredos** (raiz do repositório):

```
> node scripts/check-secrets.mjs
Varredura local: 270 arquivos de texto, 0 linhas suspeitas.
(exit 0)
```

## Resultados principais (avaliação, n = 64, média [IC 95%])

| | Δ margem vs A (BRL) | Δ utilidade vs A (BRL-eq.) | Volume P2P (EUR) | Break-even por novo atendido (BRL) |
|---|---:|---:|---:|---:|
| B, 100 bps | −2.248,01 [−2.327,01; −2.169,02] | 3.033,57 [2.947,27; 3.119,87] | 4.318,59 [4.189,00; 4.448,19] | 60,53 [57,46; 63,65] |
| **D, 200 bps** | **−2.003,55 [−2.075,53; −1.931,57]** | **2.732,24 [2.652,63; 2.811,85]** | **4.275,00 [4.145,28; 4.404,72]** | **58,00 [54,97; 61,06]** |
| C histórico (12%, R09) | 0 (reproduz A; não executável) | 0 | 0 | — |

Margem de A: R$ 2.926,90 [2.846,40; 3.007,40]. D por novo admitido: R$ 44,69 [42,28; 47,07].
D ficou no teto de 200 bps (a margem cresce em toda a grade); D recalibrado ficou em 200 bps
nas 20 variações de sensibilidade e perdeu margem contra A em todas, com IC abaixo de zero.

**Pareto (E).** Em V0 a V3, os 25 pontos (A e 24 tarifas) são não dominados na calibração e na
avaliação, para as três definições de volume: é uma curva de troca pura. Em V4 (otimista),
só 0 bps e uma vizinha (5 bps na calibração, 10 bps na avaliação) ficam não dominadas.

**Epsilon-restrição.** Sem V (V0) e com V1, nenhuma política atinge nem 50% da margem de A com
`Q ≥ 500` EUR: região inviável. V2 só com tolerância de 50% (0 bps, Δ(Π + V) = −1.218,50
[−1.313,49; −1.123,51]). V3 com tolerância de 10% escolhe 70 bps (Δ(Π + V) = −246,10
[−326,74; −165,46]). V4 é viável em tudo, com 0 bps (Δ(Π + V) = +5.725,93 [5.525,49;
5.926,38]). `Q_min` nunca foi ativa (Q > 4.200 EUR em toda a grade).

**Condições mínimas para um piloto sem perda de margem:** cerca de R$ 59,34 de valor presente
futuro por novo cliente atendido (calibração, a 200 bps), ou R$ 27,43 por ciclo mantido com
retenção de 70%. Aceitando perder 25% da margem: R$ 37,80.

## Contraexemplos e riscos residuais

- **V é hipotético.** Qualquer conclusão favorável ao P2P em margem depende de V2-V4, que não
  têm base empírica. Sem V, nenhuma tarifa executável recupera a margem de A.
- **Canibalização total da base por construção.** No gerador do R09 toda ponta de base que vai
  ao P2P teria executado no primário (migrações = pontas de base no P2P). O contrafactual com
  α = 0,5 reduz a perda de D para R$ 765,66, mas não a elimina.
- **D na borda.** O resultado "D = 200 bps" é o teto do contrato, não um ótimo interior.
- **Malha do contrato pouco ativa.** Com lotes de 10 a 100 EUR o teto efetivo bloqueou só 40
  pares em 2.304 trajetórias-política; o efeito relevante é a base da tarifa (bruto em vez do
  nocional), que muda B em −R$ 5,91 [−8,47; −3,34] de margem.
- **Não modelado:** `maxFee`, expiração, versão de política, pausa e mudança de tarifa durante
  a trajetória; dinâmica entre ciclos; reação de concorrentes.
- **Sem execução de Hardhat/forge.** A equivalência foi conferida contra valores lidos dos
  testes Solidity e contra o oráculo do teste de fuzz, copiado para Python, e não contra uma
  execução nova do contrato.
- **Gráficos só em SVG**, verificados renderizando-os num navegador headless local; não há PNG
  no repositório.
- O IC mede só ruído de Monte Carlo sob o modelo, não erro de especificação.

## Critérios de aceite (seção 6 do plano)

| Critério | Estado |
|---|---|
| Código e testes de equivalência de tarifa com Solidity | Feito (69 testes; sem nova execução do Solidity) |
| Configuração versionada, CSV bruto, fronteira de Pareto, gráficos | Feito (gráficos em SVG) |
| Relatório com hipóteses e resultados | Feito (`research/twin-v2-pareto.md`) |
| Comando único documentado | Feito |
| Sementes de calibração separadas, CRN, n e IC | Feito |
| Break-even por admitido e por atendido com intervalo | Feito |
| Região inviável e condições mínimas de piloto | Feito |
| Sensibilidade (spreads, penalidade, custos, elasticidade, volatilidade, retenção, liquidez) | Feito (retenção de forma analítica) |
| F (segmentação) | Não executado: o contrato não permite |
| Revisão independente | Pendente (Codex) |
| Gráficos e seletor de cenários no frontend | Pendente; só o `web-summary.json` foi gerado, `apps/web` não foi alterado |
