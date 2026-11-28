# Estrutura indutiva do modelo Z3

Este arquivo explicita, para cada invariante do modelo abstrato, o caso base e o passo indutivo, e indica a consulta que verifica cada um. Os nomes são os ids do pytest (`verification/z3/test_propriedades.py` e `verification/z3/test_controles.py`) e as linhas de `resultado.txt`. Tudo aqui vale para o **modelo Z3**, não para o bytecode. [Correspondência modelo–código](correspondencia.md) · [Matriz de evidências](../matriz-evidencias.md)

## Esquema da prova

Seja `Ω` a conjunção das invariantes de contexto (`context_invariants`) e do ativo (`token_invariants`) em `modelo.py`.

- **Base.** `<modelo>/base/Omega/<inv>` refuta `init ∧ ¬inv`. `init` é o estado do construtor (`initial_token`, `initial_context`, `initial_market`) com relógio em `uint64` e política válida. `<modelo>/base/existe` mostra que `init` é satisfazível (não vacuidade da base).
- **Passo.** `<modelo>/<transição>/Omega/<inv>` refuta `Ω ∧ guardas(transição) ∧ ¬inv(pós-estado)`. Como `Ω` inteira é hipótese, a prova é de indutividade **conjunta**: cada invariante pode usar as demais no pré-estado.
- **Não vacuidade do passo.** `<modelo>/<transição>/habilitada` exige um pré-estado em `Ω` que habilita a transição (sat). Sem essa testemunha, um passo com guardas contraditórias provaria qualquer coisa.
- **Necessidade das guardas.** `<modelo>/<transição>/sem/<guarda>` remove uma guarda e exige uma execução que só ela barrava (sat), ou `unsat` quando outra guarda já a implica (lista `redundant` em `propriedades.py`).

`test_controles.py::test_estrutura_indutiva_do_ativo_completa` verifica a enumeração de bases e passos dos ativos. `test_estrutura_indutiva_do_mercado_completa` verifica a enumeração das obrigações `unsat` abaixo, inclusive custódia, tentativa falha, e as 16 consultas explícitas da composição. O pytest executa cada consulta separadamente.

## Ativo (`cota` e `moeda`)

Invariantes: `relogio_uint64`, `credenciais_tipadas`, `limites_uint`, `conservacao`, `emissao_liquida`, `trava_ativa`, `politica_valida`, `k_valido`, `marca_resgate`, `atestado_no_passado`.

| Transição | Classe | Passo verificado (`<m>/<transição>/Omega/<inv>`) |
|---|---|---|
| `transfer`, `transferFrom`, `approve` | ação de usuário | cota e moeda, todas as 10 invariantes |
| `issue`, `redeem` | ação com papel | cota e moeda, todas as 10 |
| `setPolicy`, `pause`, `unpause` | governança | cota e moeda, todas as 10 |
| `setMinCoverage`, `setReserveOracle` (rotação), `attest`, `revokeAttestation` | governança / oráculo | moeda, todas as 10 |
| `credentialIssue`, `credentialRevoke`, `permanentlyExclude` | evento ambiental (registro) | cota e moeda, todas as 10 |
| `warp` | evento ambiental (relógio) | cota e moeda, todas as 10 |

Total: 10 bases + 120 passos na cota (12 transições) e 10 bases + 160 passos na moeda (16 transições).

Invariante acrescentada nesta rodada, em `controles.py`:

| Invariante | Base | Passos | Controle negativo |
|---|---|---|---|
| `validade_credencial_limitada`: `expiry ≤ now + 730 dias` para toda carteira | `indutiva/<m>/validade_credencial_limitada/base` | `indutiva/<m>/validade_credencial_limitada/{credentialIssue, credentialRevoke, permanentlyExclude, warp}`; as transições do token não recebem o contexto e o preservam por construção | `mutante/sem-validade-maxima/<m>/credentialIssue/validade_credencial_limitada` (sat) |

## Mercado

Invariantes de mercado: `taxa_nominal`, `destinatario_valido`, `oferta_tipificada`, `propostas_tipificadas`, `consumo_unico`, `sem_duplo_consumo`, `mercado_sem_custodia`. Invariantes dos dois tokens com prefixos `ativo_` e `brl_`.

| Passo | Verificação |
|---|---|
| Base | `mercado/base/Omega/<inv>` para todas, com `mercado/base/existe`. `mercado/construtor/habilitada` cobre as guardas de admissão do construtor. |
| `postOffer`, `cancelOffer`, `submitProposal{0,1}`, `cancelProposal{0,1}`, `setFeeBps`, `setFeeRecipient`, `setAssetListed`, `pauseMarket`, `unpauseMarket` | `mercado/<passo>/Omega/<inv>` para as invariantes de mercado e `mercado_sem_custodia`; tokens não mudam (enquadramento) |
| `acceptProposal{0,1}` | `mercado/acceptProposal<i>/Omega/<inv>` para mercado e para os dois tokens e `mercado/acceptProposal<i>/mercado_sem_custodia` |
| Tentativa de aceite, incluindo falha | `mercado/acceptProposal<i>/tentativa/Omega/atomica_em_Omega` verifica uma obrigação conjunta por slot; `falha_perna_{1,2,3}` testemunha a falha em cada perna. |
| Passos de ativo e BRL (`transfer`, `transferFrom`, `issue`, `redeem`) na composição | `indutiva/mercado/{ativo,brl}_<passo>/mercado_sem_custodia` (novo) |
| Passos de ambiente (`credentialIssue`, `credentialRevoke`, `permanentlyExclude`, `warp`) na composição | `indutiva/mercado/<passo>/mercado_sem_custodia` e `indutiva/mercado/<passo>/invariantes_de_mercado`, estas últimas sobre `market_invariants(m)` com `m` fixo. |
| Administração dos ativos (`approve`, `setPolicy`, `pause`, `unpause`, `setMinCoverage`, `setReserveOracle`, `attest`, `revokeAttestation`) | Obrigações no ativo isolado. No composto, saldo do mercado, contexto, ordens e o outro token ficam fixos por enquadramento. |

Os 13 passos de mercado compreendem 11 passos ordinários e dois aceites. `taxa_nominal` tem 14 consultas com a base. As duas consultas de tentativa são adicionais. Há 16 consultas `indutiva/mercado/*`: oito de custódia por movimentação dos dois tokens, quatro de custódia por contexto e quatro de ordens com `m` fixo. Para passos de token e de ambiente, as invariantes de token e contexto usam as mesmas fórmulas dos ativos isolados e a hipótese de enquadramento. A validade máxima da credencial tem base e passo no contexto isolado.

## Guardas dependentes do relógio

Uma guarda é dependente do relógio quando sua fórmula contém a variável `now`. `controles.clock_dependent_guards()` calcula a lista a partir das fórmulas e `test_guardas_dependentes_do_relogio` fixa o resultado.

| Modelo | Transição | Guardas que leem `now` |
|---|---|---|
| cota, moeda | `transfer`, `transferFrom` | `origem_prazo`, `destino_prazo`, `destravado` (trava ativa enquanto `until > now`) |
| cota | `issue` | `destino_prazo`, `prazo_cabe` (`now + lockup ≤ 2⁶⁴−1`) |
| moeda | `issue` | `destino_prazo`, `prazo_cabe`, `atestado_vigente` (`now < validUntil`) |
| moeda | `attest` | `nao_vencida`, `sem_fotografia_futura` |
| cota, moeda | `credentialIssue` | `validade_futura`, `validade_maxima` |
| cota, moeda | `warp` | `monotono` |
| mercado | `postOffer` | `prazo_futuro`, `ttl` |
| mercado | `submitProposal{0,1}` | `oferta_vigente`, `prazo_futuro`, `ttl` |
| mercado | `cancelOffer` | `oferta_vigente` |
| mercado | `cancelProposal{0,1}` | `oferta_vigente`, `proposta_vigente` |
| mercado | `acceptProposal{0,1}` | `oferta_vigente`, `proposta_vigente`, `*_origem_prazo`, `*_destino_prazo`, `*_destravado`, `brl_total_destravado` |
| todos | `redeem`, `approve`, `setPolicy`, `pause`, `unpause`, `credentialRevoke`, `permanentlyExclude`, `setMinCoverage`, `setReserveOracle`, `revokeAttestation`, governança do mercado | nenhuma |

Elegibilidade, carência, lastro e validade de ordens são avaliados no instante da chamada. O resgate administrativo não lê o relógio. `revokeAttestation` lê `now` no efeito `validUntil := min(validUntil, now)` e emite evento com a sequência preservada no Solidity. O domínio Z3 da rotação usa `now` para limitar a data de uma fotografia substituta. A guarda de `setReserveOracle` verifica papel e presença de código, como no Solidity.

## Habilitação em um estado (`vivacidade/*`)

Os oito pares para transferência, transferência delegada, emissão e resgate reagrupam guardas em precondições. Eles reutilizam os domínios das transições, os predicados de elegibilidade, carência, allowance e reserva efetiva, e as condições de pausa, teto, papel, saldo e prazo. Cada implicação `unsat` mostra que a precondição basta para habilitar a ação em um estado de Ω. Cada testemunha `sat` mostra que a precondição admite quantidade positiva. As consultas sob pausa testemunham habilitação de resgate sem credencial e de cancelamentos do mercado. Esse escopo é local a um estado e não estabelece progresso temporal, justiça de escalonamento ou correspondência com uma precondição independente do modelo.

## Eventos ambientais

Eventos externos às ações dos usuários são transições explícitas do modelo. Para cada um, o que se preserva e o que deixa de valer:

| Evento | Transição | Obrigações de pós-estado (`unsat`) | Testemunhas (`sat`) |
|---|---|---|---|
| Expiração de credencial | `warp` | 10 invariantes (`<m>/warp/Omega/*`), `<m>/warp/sem_confisco`, `evento/<m>/warp/expiracao_torna_inelegivel` | `<m>/warp/titular_elegivel_nao_indutivo` |
| Revogação de credencial | `credentialRevoke` | invariantes, `sem_confisco`, `invalida_titular_ou_operador_<i>`, `evento/<m>/credentialRevoke/titular_inelegivel` | `evento/<m>/credentialRevoke/elegivel_antes` |
| Exclusão permanente | `permanentlyExclude` | invariantes, `exclusao_permanente`, `primeira_exclusao_invalida_allowances`, `evento/<m>/permanentlyExclude/exclui_e_desativa` | `<m>/permanentlyExclude/primeira_exclusao_com_allowance_positiva` |
| Mudança de teto ou política | `setPolicy` | invariantes, `sem_confisco`, `evento/<m>/setPolicy/sem_confisco` | `<m>/setPolicy/teto_absoluto_nao_indutivo`: carteira acima do novo teto; entradas ficam bloqueadas (`carteira_restrita_sem_entrada`) |
| Déficit de reserva | `attest` com reserva menor | invariantes, `sem_confisco`, `replay_sequencia` | `moeda/attest/cobertura_global_nao_indutiva`; `evento/moeda/deficit/transferencia_e_resgate_habilitados` sob fotografia vigente e `10000 × R_ef < k × supply` |
| Aumento de k | `setMinCoverage` | invariantes, `evento/moeda/setMinCoverage/sem_confisco` | `evento/moeda/setMinCoverage/aumento_de_k_cria_deficit` |
| Revogação de atestação | `revokeAttestation` | invariantes, `evento/moeda/revokeAttestation/{preserva_sequencia,sem_atestado_vigente,trunca_validade_em_now}` | — |
| Rotação de oráculo | `setReserveOracle` | invariantes, `evento/moeda/setReserveOracle/{sem_confisco,sem_fotografia_vigente_bloqueia_emissao,mesmo_oraculo_preserva_fotografia}` | `evento/moeda/setReserveOracle/saudavel_antes_sem_fotografia_depois` (supply positivo e restrição por ausência de fotografia) e `fotografia_substituta_permite_emissao` |

Por isso a cobertura global, a elegibilidade contínua e o teto absoluto **não** são invariantes do sistema: são guardas reavaliadas na emissão e nas entradas. O que é invariante é a carência ativa, a conservação, a emissão líquida, a marca de resgate e as formas tipadas.

## Como reproduzir

```powershell
cd verification/z3
..\.venv\Scripts\python.exe propriedades.py
..\.venv\Scripts\python.exe controles.py
..\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp <pasta-temporária> .
```
