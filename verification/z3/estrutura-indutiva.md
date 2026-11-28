# Estrutura indutiva do modelo Z3

Este arquivo explicita, para cada invariante do modelo abstrato, o caso base e o passo indutivo, e indica a consulta que verifica cada um. Os nomes são os ids do pytest (`verification/z3/test_propriedades.py` e `verification/z3/test_controles.py`) e as linhas de `resultado.txt`. Tudo aqui vale para o **modelo Z3**, não para o bytecode. [Correspondência modelo–código](correspondencia.md) · [Matriz de evidências](../matriz-evidencias.md)

## Esquema da prova

Seja `Ω` a conjunção das invariantes de contexto (`context_invariants`) e do ativo (`token_invariants`) em `modelo.py`.

- **Base.** `<modelo>/base/Omega/<inv>` refuta `init ∧ ¬inv`. `init` é o estado do construtor (`initial_token`, `initial_context`, `initial_market`) com relógio em `uint64` e política válida. `<modelo>/base/existe` mostra que `init` é satisfazível (não vacuidade da base).
- **Passo.** `<modelo>/<transição>/Omega/<inv>` refuta `Ω ∧ guardas(transição) ∧ ¬inv(pós-estado)`. Como `Ω` inteira é hipótese, a prova é de indutividade **conjunta**: cada invariante pode usar as demais no pré-estado.
- **Não vacuidade do passo.** `<modelo>/<transição>/habilitada` exige um pré-estado em `Ω` que habilita a transição (sat). Sem essa testemunha, um passo com guardas contraditórias provaria qualquer coisa.
- **Necessidade das guardas.** `<modelo>/<transição>/sem/<guarda>` remove uma guarda e exige uma execução que só ela barrava (sat), ou `unsat` quando outra guarda já a implica (lista `redundant` em `propriedades.py`).

`test_controles.py::test_estrutura_indutiva_do_ativo_completa` falha se alguma invariante do ativo perder o caso base ou o passo de qualquer transição. `test_estrutura_indutiva_do_mercado_completa` faz o mesmo para o mercado.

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
| Base | `mercado/base/Omega/<inv>` para todas, com `mercado/base/existe` |
| `postOffer`, `cancelOffer`, `submitProposal{0,1}`, `cancelProposal{0,1}`, `setFeeBps`, `setFeeRecipient`, `setAssetListed`, `pauseMarket`, `unpauseMarket` | `mercado/<passo>/Omega/<inv>` para as invariantes de mercado e `mercado_sem_custodia`; tokens não mudam (enquadramento) |
| `acceptProposal{0,1}` | `mercado/acceptProposal<i>/Omega/<inv>` para mercado e para os dois tokens; `mercado/acceptProposal<i>/mercado_sem_custodia`; `mercado/acceptProposal<i>/tentativa/Omega/atomica_em_Omega` para a execução com falha em qualquer perna |
| Passos de ativo e BRL (`transfer`, `transferFrom`, `issue`, `redeem`) na composição | `indutiva/mercado/{ativo,brl}_<passo>/mercado_sem_custodia` (novo) |
| Passos de ambiente (`credentialIssue`, `credentialRevoke`, `permanentlyExclude`, `warp`) na composição | `indutiva/mercado/<passo>/mercado_sem_custodia` e `indutiva/mercado/<passo>/invariantes_de_mercado` (novo) |

As invariantes de token e de contexto sob os passos de token e de ambiente são as mesmas provadas nos modelos `cota` e `moeda`, que usam o mesmo construtor de fórmulas. A composição assume que um passo de um token não altera o outro token nem o mercado.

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
| mercado | `cancelOffer`, `cancelProposal{0,1}` | `oferta_vigente`, `proposta_vigente` |
| mercado | `acceptProposal{0,1}` | `oferta_vigente`, `proposta_vigente`, `*_origem_prazo`, `*_destino_prazo`, `*_destravado`, `brl_total_destravado` |
| todos | `redeem`, `approve`, `setPolicy`, `pause`, `unpause`, `setMinCoverage`, `setReserveOracle`, `revokeAttestation`, governança do mercado | nenhuma |

Consequência: elegibilidade, carência, lastro e validade de ordens são **guardas no instante da chamada**, não invariantes de estado. O resgate administrativo não lê o relógio.

## Eventos ambientais

Eventos externos às ações dos usuários são transições explícitas do modelo. Para cada um, o que se preserva e o que deixa de valer:

| Evento | Transição | Preserva (unsat) | Deixa de valer (testemunha sat) |
|---|---|---|---|
| Expiração de credencial | `warp` | 10 invariantes (`<m>/warp/Omega/*`), `<m>/warp/sem_confisco` | `<m>/warp/titular_elegivel_nao_indutivo`; `evento/<m>/warp/expiracao_torna_inelegivel` (unsat: após `now ≥ expiry` a carteira fica inelegível) |
| Revogação de credencial | `credentialRevoke` | invariantes, `sem_confisco`, `invalida_titular_ou_operador_<i>` | `evento/<m>/credentialRevoke/titular_inelegivel` (unsat) com `elegivel_antes` (sat) |
| Exclusão permanente | `permanentlyExclude` | invariantes, `exclusao_permanente`, `evento/<m>/permanentlyExclude/exclui_e_desativa` | — |
| Mudança de teto ou política | `setPolicy` | invariantes, `sem_confisco`, `evento/<m>/setPolicy/sem_confisco` | `<m>/setPolicy/teto_absoluto_nao_indutivo`: carteira acima do novo teto; entradas ficam bloqueadas (`carteira_restrita_sem_entrada`) |
| Déficit de reserva | `attest` com reserva menor | invariantes, `sem_confisco`, `replay_sequencia` | `moeda/attest/cobertura_global_nao_indutiva`; `evento/moeda/deficit/transferencia_e_resgate_habilitados` (saídas continuam) |
| Aumento de k | `setMinCoverage` | invariantes, `evento/moeda/setMinCoverage/sem_confisco` | `evento/moeda/setMinCoverage/aumento_de_k_cria_deficit` |
| Revogação de atestação | `revokeAttestation` | invariantes, `evento/moeda/revokeAttestation/preserva_sequencia` | `evento/moeda/revokeAttestation/sem_atestado_vigente` (unsat: não há atestado vigente depois) |
| Rotação de oráculo | `setReserveOracle` | invariantes, `evento/moeda/setReserveOracle/sem_confisco` | `evento/moeda/setReserveOracle/rotacao_bloqueia_emissao` (unsat: emissão bloqueada até nova atestação) e `saudavel_antes_restrito_depois` (sat) |

Por isso a cobertura global, a elegibilidade contínua e o teto absoluto **não** são invariantes do sistema: são guardas reavaliadas na emissão e nas entradas. O que é invariante é a carência ativa, a conservação, a emissão líquida, a marca de resgate e as formas tipadas.

## Como reproduzir

```powershell
cd verification/z3
..\.venv\Scripts\python.exe propriedades.py
..\.venv\Scripts\python.exe controles.py
..\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --basetemp <pasta-temporária> .
```
