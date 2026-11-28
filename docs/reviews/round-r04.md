# Rodada de revisão R04 — formação de preço e núcleo analítico

- Implementação: Claude, branch `feat/r04-pricing` (commit da implementação `c45d673`).
- Revisão adversarial: Codex (`docs/reviews/prompt-r04.md` → `docs/reviews/codex-r04.md`), modo somente leitura.
- Insumo adicional: análise econômica do Codex (`research/codex-analise-economica.md`, seções 1–4 e 8,
  números conferidos pelo coordenador), alinhada nesta rodada.
- Observação: o Codex não conseguiu executar o `pytest` no seu sandbox (o `.venv` local aponta para um
  Python 3.12 inacessível a ele). Os contraexemplos dele são deduções e aritmética independente; todos
  os que viraram testes foram reproduzidos aqui com a suíte local.

## Achados do Codex

| # | Severidade | Achado | Decisão | Mudança | Teste |
|---|---|---|---|---|---|
| 1 | Alta | Ótimo contínuo de Nash vira acordo sem ganho estrito após arredondar (`Q=1, B=6,03, V=6,00`, pesos 1/1/10: `P=6,0025`, `F=0,025` → vendedor com 0). | Procede. | `liquidar_nash`: maximiza o mesmo produto de Nash na malha de centavos com ganhos estritos e mesmos limites (por principal, melhor taxa inteira = piso/teto do maximizador contínuo; principais enumerados exaustivamente até 20.000 centavos). Códigos `OK`, `SEM_ACORDO_CONTINUO`, `SEM_VALOR_NA_GRADE`. `resolver_nash` passa a se declarar "ótimo contínuo". | `test_arredondamento_ingenuo_quebraria_racionalidade` (6,01/0,01 com 0,01 para cada; `B=6,02` → `SEM_VALOR_NA_GRADE`), `test_liquidacao_confere_com_forca_bruta` (3 casos contra enumeração completa da malha), `test_nash_tres_partes_exemplo_k_36_50` (confere via `quote()`). |
| 2 | Alta | "Excedente total vs. sem P2P" usa `u_b`, `u_v` (contra B e V) mesmo quando o contrafactual da margem diz que uma ponta não usaria o canal direto. | Procede. | `quote()` aceita `reserva_comprador` (B\*) e `reserva_vendedor` (V\*); `u_b`, `u_v` continuam contra os preços diretos (SPEC); o excedente total usa `g_b = B*−QP−F`, `g_v = QP−V*`, e há aviso quando as reservas não são informadas. | `test_alternativas_efetivas_nao_misturam_contrafactual` (B\*=600, margem 49: `g_b=9,15`, `ΔM=−43,15`, total 0,00). |
| 3 | Alta | LP emite fluxos incompatíveis com o MVP: preenchimento parcial (SPEC 4.3), saldo/teto por id de oferta e não por carteira, lotes abaixo de 0,01. | Procede. | Saldo e teto agregados por `carteira`; `modo="mvp"` com `scipy.optimize.milp` (ofertas de venda inteiras, sem pacote novo); no modo analítico cada casamento lista `pendencias` e o resultado expõe `liquidavel_mvp`. | `test_mvp_preenchimento_integral`, `test_mvp_escolhe_ofertas_inteiras_otimas`, `test_saldo_e_teto_agregados_por_carteira`, `test_unidade_minima_do_token`. |
| 4 | Média | O objetivo maximizava a sobra dos usuários e chamava isso de excedente total; a taxa é transferência. | Procede. | `objetivo="total"` (padrão, `π−ρ−k`) ou `"usuarios"` (`π−f−ρ`); os dois números são sempre reportados. | `test_objetivo_total_vs_usuarios` (instância do Codex: 1 troca vs. 2 trocas; 7/9 vs. 6/10). |
| 5 | Média | `taxa_min=None` produz taxa negativa que `quote()` rejeita. | Procede. | `taxa_min` obrigatório e ≥ 0 (subsídio não suportado, igual a `quote()`). | `test_parametros_invalidos` (`taxa_min=None`, `−0,01`). |
| 6 | Média | Pesos extremos (1, 10⁵⁰, 1) perdem a menor parcela em 50 dígitos e caem no `assert`; `K`, `S` e pisos usavam o contexto Decimal do chamador. | Procede (parcialmente resolvido). | `K`, `S`, pisos e limites calculados no contexto de 50 dígitos; parcelas livres calculadas diretamente pela proporção dos pesos; `assert` trocado por resultado `acordo=False` com motivo explícito; o par (P, F) reconstruído é revalidado. Com 10⁵⁰ a resposta agora é "Sem acordo calculado: … precisão numérica", não uma solução. | `test_pesos_extremos_nao_quebram`. |
| 7 | Média | Margem primária líquida negativa (custo primário > spread) era rejeitada. | Procede. | `margem_primaria_perdida` aceita sinal em `quote()`, `margem_incremental_instituicao` e `ParametrosBarganha`; custos e receita nova continuam ≥ 0. | `test_margem_primaria_liquida_negativa` (`ΔM = 10,35`), `test_margem_primaria_liquida_negativa_aceita`. |
| 8 | Média | A memória mostrava `10.000 × 5,85` para `P = 5,850049`; a decomposição exibia `VP × s` mas calculava diferença de saldos; `quote()` não recebia um VP calculado. | Procede. | Preços exibidos com todas as casas significativas (até 10); fórmulas da decomposição descrevem a diferença de saldos arredondados; `quote(..., reserva_vendedor=, origem_reserva_vendedor=)` recebe o VP de `valor_venda_futura` com sua origem na memória. | `test_memoria_reproduz_conta_com_preco_de_muitas_casas`, `test_reserva_do_vendedor_por_venda_futura`. |
| 9 | Média | Compatibilidade em float perde a aresta de excedente exatamente zero; fluxo abaixo da tolerância some da lista mas fica no objetivo. | Procede. | Compatibilidade comparada em Decimal; métricas recalculadas a partir dos fluxos publicados. | `test_aresta_de_excedente_zero_e_metrica_coerente`. |
| 10 | Baixa | Testes fracos: exclusão de B2S2 passaria mesmo com a aresta construída; grade podia não ter ponto viável; SciPy sem `res.success`. | Procede. | Resultado expõe `pares_compativeis` e o teste verifica a construção; grade exige ponto viável; referência SciPy exige `success` e objetivo finito. | `test_compatibilidade_de_preco_e_preco_sugerido`, `test_forma_fechada_*`. |

Decisões discutíveis apontadas pelo Codex:

- **Bases DU/252 e DC/365 na paridade.** Aceito: `forward_paridade_coberta(..., T_fx=...)`. Teste
  `test_paridade_com_bases_diferentes` reproduz 6,033169 (bases próprias) vs. 6,032966 (mesma base).
- **Baseline de taxa fixa sem acordo preenchia excedentes (`e_v = 0`).** Aceito: agora `excedentes = {}`
  e `excedente_total = None` sem acordo (`test_baseline_taxa_fixa_sem_excedente_bilateral`).
- **Positividade estrita vs. `U_i ≥ d_i` da SPEC.** Mantida a positividade estrita, registrada como
  divergência para decisão humana (abaixo).

## Alinhamento com a análise econômica (seções 1–4 e 8)

Adicionado, com testes que afirmam os números exatos em BRL (2 casas, Decimal):

1. `margens_por_ponta`: `m_b = 20`, `m_v = 49` (= spread 20 + penalidade 29 sobre a recompra bruta de
   580); `custo_liquido_instituicao`: `K = k_I + α_b m_b + α_v m_v − G` = 36,50 (α = 50%) e 71,00
   (α = 100%); `alpha_maximo_cobertura` = 3,85/69 ≈ 5,58%. Com K = 71 > 69 = B − V, `resolver_nash`
   devolve sem acordo com "nenhuma tarifa" no motivo.
2. Nash a três partes: `Z = 32,50`, `F* = 47,33…`, `P* = 5,618333…`; `liquidar_nash` dá principal 561,83,
   taxa 47,33, comprador paga 609,16, ganhos 10,84 / 10,83 / 10,83 (viabilidade checada depois do
   arredondamento). Teto de taxa: F fixa no extremo e `W − F` é repartido por `w_b : w_v`
   (`test_teto_de_taxa_reparte_o_resto_pelos_pesos`).
3. Dois estágios: `preco_bilateral` (`P(F) = (V* + θ(W − F))/Q`) e `tarifa_lider_uniforme`
   (`(69 + 36,50)/2 = 52,75`).
4. `valor_venda_futura`: forward 6,346153…, líquido futuro 613,46, VP 557,69, deságio 55,77; sem hedge
   5,40 → 474,55 e 6,80 → 597,58; 104 EUR → 580,00.
5. `regiao_viavel` (alias `feasible_region`): principal de 551,01 a 614,14 no exemplo 6.1; códigos
   `TARIFA_ESGOTA_EXCEDENTE` e `SEM_VALOR_NA_GRADE`.

## Divergências registradas (SPEC 13: contraexemplo e resolução, para o responsável humano)

1. **Participação com ganho zero.** A SPEC 6.3 escreve `U_i ≥ d_i`; o pacote exige ganho estrito.
   Contraexemplo: `B = 620`, `V = 551`, `K = 69`, reservas zero. `P = 5,51`, `F = 69` dá ganhos
   (0; 0; 0), admissível pela SPEC, mas o produto de Nash é 0 e os logs não existem (a própria SPEC
   manda usar logs só com excedentes estritamente positivos). Resolução adotada: sem acordo quando
   `S ≤ 0`. Efeito no R09: a contagem de acordos exclui casos de indiferença. Decisão humana pendente.
2. **Atribuição do deságio.** `decompor_desagio` (tempo → spread → penalidade, spread sobre o VP) e
   `valor_venda_futura` (condições comerciais em T, depois desconto, como na análise) dão o mesmo
   líquido, mas atribuições diferentes. Contraexemplo: `Q = 100`, `y_T = 6,5`, `s = 2%`, `δ = 5%`,
   `r = 10%`, `T = 2`. Ambos: líquido em VP 500,12. Atribuição: spread 13,00 (reais em T) vs. 10,74
   (reais de hoje); penalidade 31,85 vs. 26,33; deságio temporal 105,03 vs. 112,81. Nenhuma é dupla
   contagem (os componentes de cada uma somam exatamente o total). Resolução: manter as duas, com a
   convenção declarada na memória; usar `valor_venda_futura` para a reserva do vendedor que espera.
3. **"As vantagens somam 69".** A análise aponta ambiguidade na SPEC 6.1. A memória já rotula a linha
   como "Soma das vantagens antes de custos e contrafactual" e a taxa como "Receita bruta (não é
   lucro)"; não há divergência numérica.

Não há divergência matemática aberta entre a implementação e a revisão sobre a forma fechada: o Codex
confirmou a transformação afim, a concavidade estrita, a enumeração das faces e o critério exato de
viabilidade em aritmética exata.

## Resultado

Suíte final (executada localmente, `economics\.venv\Scripts\python -m pytest`): `129 passed in 4.15s`.
