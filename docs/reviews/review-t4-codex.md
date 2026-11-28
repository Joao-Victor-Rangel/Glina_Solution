# Revisão independente T4 — matriz de evidências formais

Revisão de `17b3c2f6dfe94cf27d16f03152b6d321c58fd8b8`, com referências de produção em `4ef65d1`. As contagens de Z3, pytest, Hardhat padrão e deep e compilação CVL coincidiram com as da matriz. A leitura encontrou diferenças entre os enunciados e a evidência, sobretudo em papéis, equivalência de prévia, exclusão do operador, rotação e cobertura de fuzz. Os resultados Z3 se aplicam às fórmulas do modelo. O Prover ficou `não executada` nas 17 linhas.

## Achados

| Achado | Severidade | Arquivo:linha | Evidência (comando e saída) | Sugestão |
|---|---|---|---|---|
| A1. Linha 7 atribui `provada-modelo-z3` a papéis distintos e cita somente remoções de guardas. | Média | `verification/matriz-evidencias.md:46`, `verification/z3/propriedades.py:37`, `verification/z3/modelo.py:344` | E1, filtrado por nome de guarda, retornou 25 `sat` (8 cota, 12 moeda, 5 mercado). Os nomes de papel rotulam um booleano compartilhado em cada cena. As consultas citadas demonstram necessidade da guarda no modelo, sem representar IDs, hierarquia ou distinção entre papéis. | Usar `especificada` para a alegação atual no Z3, ou restringir a linha à exigência do booleano e citar obrigações `unsat` para esse enunciado. Manter a distinção de IDs na evidência CVL/Solidity. |
| A2. Linha 3 generaliza a equivalência entre prévia e execução. | Média | `verification/matriz-evidencias.md:42`, `contracts/src/SecondaryMarket.sol:492`, `verification/certora/SecondaryMarket.spec:722`, `contracts/test/Market.t.sol:1052` | E2 retornou 8 implicações `unsat` e 8 precondições positivas `sat` para ações de token. E4/E5 passaram no fuzz de prévia do mercado com ordem recém-criada, vendedor correto e hash corrente. `previewSettlement` calcula cotação e checa pernas. O aceite também verifica autoria, hash, estado, pausa, listagem, políticas e limites de tarifa. A própria afirmação CVL tem `orderAllowed` como premissa. | Delimitar a prévia de mercado às pernas e condicionar a equivalência à validade da ordem e da chamada. Citar as exceções D2 para emissão e os testes diferenciais para as transferências. |
| A3. Linha 11 atribui preservação à exclusão inicial do operador. Também falta uma obrigação citada para reemissão do operador para outros titulares. | Média | `verification/matriz-evidencias.md:50`, `contracts/src/IdentityRegistry.sol:54`, `contracts/src/IdentityRegistry.sol:62`, `verification/z3/propriedades.py:104`, `contracts/test/Fix1.t.sol:155` | E1 tem 18 `unsat`: por ativo, quatro casos de revogação, quatro de reemissão do próprio titular e um de revogação de operador já excluído. Em Solidity, a primeira exclusão chama `_revoke` e incrementa a geração. E4/E5 executaram teste que chama `revoke` sobre operador já excluído. Diagnóstico Z3 adicional: `exclusao inicial pode zerar allowance sat` e `reemissao-operador (violacao) unsat` em ambos os ativos, este último com operador em quarentena e allowance positiva para um titular distinto. | Atribuir a preservação à revogação posterior. Distinguir reemissão após revogação de renovação ainda ativa. Citar obrigação específica para reemissão do operador sobre allowances dos demais titulares. |
| A4. Linha 13 trata o bloqueio após rotação como geral e cita um teste de validação de token como evidência de validação do endereço do oráculo. | Média | `verification/matriz-evidencias.md:52`, `contracts/src/TokenizedCurrency.sol:75`, `verification/z3/modelo.py:367`, `verification/certora/TokenizedCurrency.spec:273`, `contracts/test/Reserve.t.sol:557` | E2 retornou `rotacao_bloqueia_emissao: unsat` e `saudavel_antes_restrito_depois: sat` para pós-estado explicitamente zerado. `setReserveOracle` só troca o ponteiro, aceita o mesmo endereço com código e consulta a fotografia armazenada no destino. A cena CVL inclui destino com fotografia preexistente. Entre os unitários, `test_RevertWhen_TokenNotContract` chama `oracle.submit`; a rejeição do oráculo EOA está em `test_RevertWhen_NonRoleChangesReserveGovernance` (:631–633). `test_NotConfigured_And_NoAttestation` cobre configuração inicial e `test_Events` troca endereço com assert de evento. | Restringir o bloqueio ao destino sem fotografia vigente. Citar os testes corretos e explicitar que verificações de transição da fotografia antiga para outra ficam na especificação CVL. |
| A5. A composição do mercado foi ampliada, com escopo menor que um fechamento explícito de todas as transições. | Média | `verification/z3/estrutura-indutiva.md:42`, `verification/z3/controles.py:198`, `verification/z3/test_controles.py:54`, `docs/reports/t4-matriz-formal.md:13` | E2 tem 16 `indutiva/mercado/*` `unsat`: oito de custódia por movimento dos dois tokens, quatro de custódia por contexto e quatro sobre `market_invariants(m)` sem alteração de `m`. Administração dos tokens (`approve`, `setPolicy`, pausa, `setMinCoverage`, `setReserveOracle`, `attest`, `revokeAttestation`) tem passo na moeda isolada. No composto, os campos de custódia, contexto e ordens ficam estáveis por enquadramento. A validade máxima nova se prova isoladamente por contexto. O teste estrutural não exige consultas de custódia para todos os passos de mercado, nem as quatro consultas de ordens por contexto. | Documentar quais passos foram consultados e quais decorrem de enquadramento. Se o teste for apresentado como verificador da completude, validar a enumeração e as obrigações efetivas, inclusive custódia e tentativa falha. |
| A6. O runner de mutantes mede desaparecimento de teste verde, que pode contar uma suíte abortada como morte. | Média | `verification/mutantes-solidity.mjs:48`, `verification/mutantes-solidity.mjs:119` | Leitura do código: `failed = baseline.passing − run.passing`. Não exige que o teste apareça como falha explícita, que o resumo seja completo ou que `spawnSync` tenha retornado resultado utilizável. Um erro de ferramenta com saída vazia fora das regex de infra/compilação deixa `passing` vazio e torna todos os testes candidatos a morte. `restore` está em `finally` após `mutate` retornar. A alteração ocorre na cópia, e um erro durante a própria troca pode deixá-la parcial. | Exigir falha individual explícita, inventário e contagens coerentes, registrar execução inconclusiva e incluir a troca no trecho protegido pela restauração. |
| A7. O checklist define aprovação escrita e ausência de cobrança, mas o wrapper não verifica esses fatos. | Média | `verification/certora/ordem-prover.md:5`, `verification/certora/run-cloud.ps1:8` | Leitura: o script exige a presença de `-Confirm`, de uma chave e de um caminho `.conf` existente sob a árvore Certora. O comando de cada linha do roteiro já contém `-Confirm`. O wrapper avisa sobre cobrança e chama o CLI uma vez. Não confere plano/produto/cota, registro de aprovação, ordem, commit, resultado de E7, varredura ou arquivamento por regra e `satisfy`. Também não fixa destinos/sanidade além da configuração e defaults do CLI. | Tratar os itens como controles humanos e registrar evidência por configuração antes de invocar o comando. Se o objetivo for impedir execução fora do roteiro, vincular a chamada a essa aprovação e às pré-checagens verificáveis. |
| A8. A descrição de vivacidade exagera a independência semântica da formulação. | Média | `verification/z3/controles.py:96`, `verification/z3/modelo.py:281`, `verification/z3/modelo.py:305` | E2: 8 `unsat` e 8 `sat` positivos, mais 2 resgates sob pausa e inelegibilidade. A precondição reutiliza `tx[name].domain` (em delegada, o domínio de `transfer` hoje igual), `unlocked`, `effective_allowance` e `effective_reserve`. Teto, pausa, saldo, papel, prazo e cobertura repetem ou reagrupam as guardas. A elegibilidade é escrita com `eligible`, que expande os mesmos predicados na projeção. | Descrever como suficiência para habilitação em um único estado `Ω` e testemunhas de satisfazibilidade. Formular precondições independentes a partir da especificação para testar correspondência semântica. |
| A9. Atribuição de fuzz ampla demais nas linhas 2, 8, 12, 14 e 17. | Média | `verification/matriz-evidencias.md:41`, `verification/matriz-evidencias.md:47`, `verification/matriz-evidencias.md:51`, `verification/matriz-evidencias.md:53`, `verification/matriz-evidencias.md:56` | E4/E5 passam nos testes citados. Leitura: a exclusão permanente está em unitário dirigido, fora dos atores do fuzz da linha 2. Na linha 8, o fuzz varia tarifa dentro do teto e usa `maxFee = type(uint128).max`. Na linha 12, cancelamento sob pausa só aparece no unitário citado. Na linha 14, handlers usam resgatador autorizado e limitam a quantidade ao saldo antes da chamada. Na linha 17, `attest`/`attestHeld` usam sequência `+1`, TTL dentro do limite, assinatura válida, mesmo token e marca realizada. `invariant_OracleAndTokenAgree` compara cobertura e reserva efetiva, sem submeter entradas inválidas para testar as respectivas rejeições. | Qualificar `testada-fuzz` por dimensão, indicando unitários para os limites e rejeições que eles cobrem. |
| A10. O relógio das guardas está quase correto, mas a tabela mistura cancelamentos e a ausência de dependência na guarda com o efeito da revogação. | Baixa | `verification/z3/estrutura-indutiva.md:65`, `verification/z3/modelo.py:384`, `contracts/src/ReserveOracle.sol:244` | Diagnóstico com `clock_dependent_guards()`: `cancelOffer oferta_vigente`, `cancelProposal{0,1} oferta_vigente,proposta_vigente`. `revokeAttestation` não tem guarda de relógio, mas seu pós-estado usa `now` para truncar a validade, como no Solidity. O teste de relógio cobre apenas parte das entradas da tabela. | Separar os dois cancelamentos e registrar leitura no efeito, além da lista de guardas. |
| A11. A tabela ambiental mistura resultados e usa “déficit” para uma testemunha que também admite fotografia vencida. | Baixa | `verification/z3/estrutura-indutiva.md:75`, `verification/z3/controles.py:155`, `verification/z3/modelo.py:257` | E1/E2 confirmaram as testemunhas citadas. O diagnóstico reproduziu `sat` impondo fotografia vencida à testemunha de transferência/resgate. Impondo fotografia vigente e `R_ef × 10000 < k × supply`, também obtive `sat` em consulta adicional. `saudavel_antes_restrito_depois` admite supply zero (`sat` adicional). A rotação para oráculo vazio implica restrição por falta de fotografia. As obrigações de inelegibilidade, revogação e bloqueio descritas como `unsat` aparecem na coluna intitulada `sat`. | Reservar “déficit” para insuficiência numérica, declarar a restrição por falta de fotografia e separar pós-condições `unsat` de testemunhas `sat`. |
| A12. A indução principal fecha os passos modelados, com uma contagem de passos do mercado deslocada por um. | Baixa | `verification/matriz-evidencias.md:101`, `verification/z3/estrutura-indutiva.md:42`, `verification/z3/propriedades.py:217` | E1 retorna 14 `mercado/*/habilitada`, incluindo `mercado/construtor/habilitada`. São 13 passos ordinários, 11 de mercado e dois aceites, além da base. `taxa_nominal` tem as 14 consultas justamente porque inclui a base. A tentativa falha tem obrigação conjunta por slot. Cota tem 12 passos e moeda 16. | Contar a base e a tentativa separadamente e trocar a referência genérica a 16 passos dos dois ativos por 12 e 16. |
| A13. A afirmação de igualdade do diretório Certora omite um arquivo novo. O enunciado de atomicidade omite o sucesso com tarifa zero. | Baixa | `verification/matriz-evidencias.md:24`, `verification/matriz-evidencias.md:44`, `verification/z3/correspondencia.md:13` | `git grep -n ... 4ef65d1 -- contracts/src` conferiu as âncoras da coluna Código nas 17 linhas. `git diff 4ef65d1 HEAD -- verification/certora` inclui `ordem-prover.md`, com cenas, mutantes e scripts preexistentes iguais. No caso de tarifa zero, E1 retornou `duas_pernas_taxa_zero: sat` e o unitário correspondente passou em E4/E5. | Incluir as duas pernas com tarifa zero e limitar a afirmação de igualdade em Certora aos arquivos preexistentes. Atualizar as âncoras antigas da correspondência. |

## Conferência das 17 linhas

Em todas as linhas a evidência CVL executada é `compila-local` (E7). Regras de sucesso, `satisfy`, sanidade e controles negativos CVL continuam `não executada` no Prover. A tabela abaixo avalia o escopo das fontes e dos resultados locais por subpropriedade.

| Linha | Modelo Z3 | Solidity e especificação CVL |
|---|---|---|
| 1 Conservação | `provada-modelo-z3` sustentado: 30 de conservação, 30 de emissão líquida e dois deltas de liquidação `unsat`. | `testada-fuzz`: seis testes/invariantes citados. As regras CVL citadas tratam de tokens. `acceptIsAtomic`, citada na linha 5, é a referência CVL direta para deltas e supply na liquidação. |
| 2 Autorização | `provada-modelo-z3` para as 28 consultas `unsat`: autorização, carência, teto, carteira restrita e mercado excluído. Remoções testam necessidade quando a guarda é isolável. | `testada-fuzz` para movimentação, validade, carência, grupos, pausa e checagens amostradas de teto. Fuzz diferencial vê o mesmo código de guarda na prévia e execução. Exclusão permanente tem cobertura dirigida em `Fix1.t.sol` e em CVL. |
| 3 Prévia e rejeição | `provada-modelo-z3` para suficiência das oito precondições e para equivalência de emissão com papel/prazo. Nenhuma consulta citada estabelece a equivalência geral da prévia do mercado. D2 é confirmada por duas testemunhas por ativo. | `testada-fuzz` na comparação entre prévia/execução e nos contadores de rejeição, nos cenários testados. Emissão baseada em lastro também é diretamente comparada em `Reserve.t.sol:750–762`. Prévia do mercado tem as condições de A2. |
| 4 Lastro | `provada-modelo-z3` no instante da emissão (2 `unsat`); `contraexemplo` à cobertura global (supply 10, reserva 5). | `testada-fuzz` para cobertura, validade e resgates entre fotografias. Campanha parte com oráculo instalado. Ausência de oráculo é exercitada pelo unitário de `Reserve.t.sol:223` e especificada em CVL. |
| 5 Atomicidade | `provada-modelo-z3` (4 `unsat`), dados rollback e commit definidos na construção da transição. Dez testemunhas de falha ou mutação sem rollback. | `testada-fuzz`: falha tardia na perna gross ou tarifa em `SettlementRollback.t.sol`, além do invariante de deltas. Os seis unitários `test_Atomic_*` incluem validação anterior às pernas. Sucesso com tarifa zero pula a terceira perna. |
| 6 Allowance | `provada-modelo-z3` para débito efetivo, tanto finito quanto infinito, em dois `unsat`; geração divergente vale zero pela definição de `effective_allowance`. | `especificada`: os unitários em Fix1 e HappyPath verificam débito. O teste de Policies confirma prévia e execução para allowance máxima, mas não lê o saldo da allowance depois. A preservação do valor máximo aparece diretamente na implementação OZ e na regra CVL. |
| 7 Papéis | As 25 consultas citadas são `sat`. `provada-modelo-z3` excede o enunciado, conforme A1. | `especificada` pelos unitários de autorização e separação. CVL tem regras de administração e invariantes de IDs para token e mercado, além das guardas específicas das demais cenas. |
| 8 Tarifa | `provada-modelo-z3` para teto nominal (14 `unsat` com a base), arredondamento, teto efetivo e `maxFee` (2 `unsat` para cada). | `testada-fuzz` para fórmula, limite efetivo e os `bps` amostrados; rejeição nominal acima de 200 e limite contratual variável `maxFee` têm evidência unitária. `acceptIsAtomic` é a melhor referência CVL para o limite contratual. |
| 9 Replay | `provada-modelo-z3`: sequência da atestação, replay e proposta concorrente e invariantes de consumo (`unsat`). | `testada-fuzz` para consumo da oferta e concorrência no mercado; replay de atestação tem unitários e regras CVL. |
| 10 Termos | `provada-modelo-z3`: 19 `unsat` (13 congelamentos, 2 capturas, 2 versões e 2 conteúdos). Hashes e domínio são abstraídos. | `especificada` é apropriado para congelamento e rejeição de cotação antiga. Fuzz de prévia varia o teto antes da proposta, exercitando a captura pelo caminho feliz sem testar termos antigos. |
| 11 Gerações | Os 18 `unsat` sustentam revogação, reemissão do titular e revogação de operador já excluído. A alegação sobre exclusão inicial é contrariada por A3. | `especificada`: os testes de Fix1 tratam de renovação, revogação, reemissão e de revogar operador já excluído. CVL aborda alterações do registro e invalidade da allowance. |
| 12 Pausa | `provada-modelo-z3` para guardas de movimentação/emissão e preservação de `Ω`. Resgate sob pausa tem testemunhas; cancelamentos no mercado independem da pausa por construção em `market_steps`. As consultas citadas na linha não incluem testemunhas de cancelamento com mercado pausado. | `testada-fuzz` para movimentação e emissão com pausa do token. Resgate durante sequências de pausa pode ocorrer no handler. Cancelamento sob pausa só é asserção dirigida no teste citado. Regras CVL citadas focam o token. |
| 13 Rotação | `provada-modelo-z3` para rotação a oráculo sem fotografia, com guarda booleana de código. O enunciado geral excede D11 (A4). | `especificada` com a correção de referências e escopo em A4. CVL escreve cenários separados para destino vazio, destino com fotografia e oráculo que reverte. |
| 14 Resgate | `provada-modelo-z3` para preservação e habilitação sob as precondições. O limite da trava bruta do titular resgatado está no efeito de `redeem`; E1 testa a trava ativa agregada. Consulta adicional obteve `unsat` para violação da trava bruta do titular e resgate habilitado sem papel, em ambos os ativos. | `testada-fuzz` para resgates válidos e supply em sequências. A trava também é observada por `invariant_LockMatchesModel` e `invariant_ActiveRawLockFitsBalance`, sem isolar resgate nessas invariantes. Limite de papel, saldo e ajuste dirigido têm outra evidência (A9). |
| 15 Política e k | `provada-modelo-z3` para validade, versão, preservação e `k` no intervalo modelado. `contraexemplo` ao teto absoluto (10 → 5, saldo 10). | `testada-fuzz` delimitado a `k` e seus efeitos na emissão. Há fuzz que varia uma política antes da proposta para observar prévia/execução. Os unitários citados verificam regras de mudança, versão e redução de teto. |
| 16 Revogação | `provada-modelo-z3`: 30 passos, inelegibilidade, preservação de fundos e sequência e expiração imediata da fotografia revogada. Duas testemunhas de titular elegível antes da revogação. | `testada-fuzz` para credencial no handler de cota, com atestação revogada em unitário. CVL escreve a revogação da credencial e a preservação da sequência do oráculo. |
| 17 Atestação | Há 25 consultas sob `moeda/attest`. `provada-modelo-z3` sustenta invariantes de marca/prazo e avanço de sequência no modelo. Token correto, assinatura, salto e validade máxima são guardas, com testemunhas de remoção; nenhuma destas testemunhas é uma prova de autenticação ou de implementação dos limites. | `testada-fuzz` para aceitação de entradas válidas geradas e concordância nas vistas. Checagens negativas de sequência, marca, datas e criptografia têm unitários específicos. A9 delimita o alcance do invariante citado. |

## Indução, mutações e correspondência

- **Indução.** As dez invariantes de contexto/token têm bases e todos os passos dos geradores atuais, 120 passos na cota e 160 na moeda, além de dez bases em cada. `validade_credencial_limitada` tem duas bases e oito passos de contexto. Ações que preservam contexto preservam a validade por enquadramento. Os 11 passos de ordens/governança e os dois aceites cobrem as seis invariantes de ordens. Custódia tem base, passos ordinários e consulta específica para cada aceite. Nos dois aceites a prova de tentativa preserva `Ω` conjunta mesmo com falha por perna. A ampliação em E2 cobre custódia nos passos de movimento e de contexto, com os demais passos de token justificados conforme A5. Os testes de estrutura verificam conjuntos de nomes fixos, e o teste do mercado tem cobertura estrutural parcial.
- **Vivacidade.** O resultado mostra que o estado e os argumentos que satisfazem as precondições escritas habilitam a ação no passo corrente. As testemunhas mostram existência com quantidade positiva. A formulação é insuficiente para progresso eventual, inclusão, execução futura, equivalência de prévias ou ausência de rejeição no Solidity. A composição de tentativa confirma o rollback interno assumido pelo modelo.
- **Relógio e eventos.** A classificação restante bate com o uso sintático de `now` nas guardas do modelo e com os cheques Solidity correspondentes. Tanto a credencial quanto a atestação deixam de estar vigentes na igualdade ao prazo. Expiração de ordem é derivada e a proposta também pode ficar `Void`; não há transação de expiração no Solidity. Revogar credencial e alterar política preservam saldos. Revogar atestação preserva a sequência e encerra vigência. Aumentar `k` com fotografia vigente pode criar déficit. A tabela pode distinguir a expiração de fotografia por `warp` e a ausência de fotografia após rotação, conforme A10–A11.
- **Mutantes Z3.** E2 reproduziu 18 `original/... unsat` e 18 `mutante/... sat`, cobrindo sete das oito variantes. `sem-teto` (6 pares) remove a guarda compartilhada de entrada e mata a obrigação de teto. `sem-carencia` (4) troca destravado por saldo e rompe a trava ativa. `sem-debito-allowance` (2) mantém a guarda e suprime a escrita, contrariando o débito efetivo. `sem-cobertura` (1) remove a desigualdade equivalente à checagem de reserva/representabilidade e mata o lastro de emissão. `replay-oraculo` (1) troca `>` por `>=` e mata o avanço estrito. `sem-validade-maxima` (2) retira apenas o limite superior e viola a invariante de validade. `sem-perna-tarifa` (2) preserva as guardas e substitui o estado após a tarifa pelo estado após gross. Sua obrigação é a projeção de quatro deltas de `deltas_sem_escrow`, suficiente para denunciar a perna omitida, embora a consulta de E1 verifique deltas adicionais e supply. `motivo-trocado` omite-se do Z3 por D1. Os diffs confirmaram as alterações de comportamento, além de imports redirecionados para as cenas. Variantes que usam wrapper de cota em CVL também são aplicadas à moeda na cópia Solidity via base compartilhada. Os pares Z3 para os dois ativos generalizam a mutação compartilhada à projeção abstrata.
- **Hipóteses e divergências.** H1–H10 e D1–D11 descrevem as principais fronteiras, com os seguintes complementos de leitura. Em H2, há uma allowance por titular para um operador fixado no índice do mercado, enquanto Solidity armazena pares arbitrários. H2/H4 também devem explicitar que a projeção omite bits de outros grupos no hash da política, além dos IDs e estados derivados no mercado. H8 usa um único registro/relógio e dois tokens do tipo moeda no mercado. H9 descreve handlers, porém testes fuzz independentes chamam `setFeeBps` e `setPolicy` (`Market.t.sol:991,1050`); a afirmação geral de que tarifa e política só têm unitários precisa desse recorte. D7 deve precisar que a aprovação zero do modelo regrava gerações, enquanto Solidity mantém as antigas. A primeira exclusão pode invalidar a allowance, e no modelo ela só atinge a quarta carteira. Solidity exige código no endereço excluído e permite excluir qualquer carteira com código (`IdentityRegistry.sol:62–71`), além de aceitar grupos `uint8`; o modelo restringe grupos a 0/1. D11 pode explicitar que o registro persiste no oráculo antigo mesmo depois da troca. Oráculo com código arbitrário que reverte ou devolve fotografia sintética é fronteira para `canIssue` e `reserveStatus` (`TokenizedCurrency.sol:93–108,121–126`), tal como descrito no CVL para a variante que reverte. `ReserveOracle.submit` trabalha por endereço de token, admite relayer livre e faz leituras externas; `ativo_correto` no Z3 é um predicado da projeção a um token, sem restrição de que o oráculo real tenha um único token. O marcador de déficit dos eventos está fora do modelo, como já consta na correspondência. D9 foi confirmado com `git show 4ef65d1:verification/z3/resultado.txt`, que termina com 812 consultas (288 `sat`, 524 `unsat`).
- **Ordem do Prover.** A ordem moeda → cota → mercado → settlement → oráculo → identidade antes de mutantes faz sentido pelas dependências de evidência e pela prioridade documentada. São escolhas humanas. `rule_sanity` é `advanced` em moeda, mercado e settlement e `basic` em cota, identidade, oráculo e variantes. O wrapper só transmite a configuração selecionada ao CLI. A validação de conta, produto, cota, autorização, ordem, árvore de fontes e leitura dos relatórios permanece no checklist (A7).

## Execuções locais

O lançador Python da venv retornou saída 103 no diagnóstico e o wrapper Certora terminou com saída 1. Ambos registraram `No Python at ...WindowsApps...Python.3.12...python.exe`. Repeti E1–E3 usando Python **3.12.14** em `%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe` com `PYTHONPATH` apontando para `verification/.venv/Lib/site-packages` e bytecode desabilitado. E7 usou o `-PythonHome` documentado. As junções `verification/.venv` e `verification/.tools` apontam para os diretórios homônimos de `%USERPROFILE%\.openclaw\glina-fix1`. `contracts/node_modules` aponta para `%USERPROFILE%\.openclaw\glina-nexus-workspace\contracts\node_modules`. Node v24.18.0, Hardhat 3.23.0, Z3 5.4.1, pytest 9.2.0, Certora CLI 8.20.3, OpenJDK 21.0.13.1, solc 0.8.28+commit.7893614a e OpenZeppelin 5.6.1.

A primeira cópia temporária Hardhat ficou sem a junção por passagem de parâmetro do PowerShell e o npm offline retornou `ENOTCACHED`. Depois de ajustar a junção, o cache compartilhado retornou `MultiProcessMutexTimeoutError ... after 60000ms`, inclusive no original da primeira tentativa de E6 (saída 2 do script). Repeti com `LOCALAPPDATA` e cache npm voltados para `%TEMP%\codex-review-t4`, copiando os compiladores 0.8.28 nativo e WASM e seus catálogos do cache Hardhat já presente. E4/E5 usaram cópia da árvore de teste com configuração e fontes idênticas, `npx.cmd` em PowerShell, npm offline e telemetria desativada. E7 usou os diretórios ignorados que o wrapper gera internamente. Logs e diagnóstico adicional ficam em `%TEMP%\codex-review-t4`.

### Início, fim e contagens observadas

**E1** em `verification/z3`, `python.exe propriedades.py` com o interpretador descrito acima. Saída 0.

```text
Z3 5.4.1 | timeout=10000 ms/consulta | random_seed=0
cota/base/existe: sat (esperado sat)
cota/base/Omega/relogio_uint64: unsat (esperado unsat)
...
mercado/acceptProposal1/sem_teto_efetivo_taxa_de_cem_por_cento: sat (esperado sat) | gross=1, bps=200, fee=1
918 consultas: {'sat': 328, 'unsat': 590} | divergências: 0
```

**E2** em `verification/z3`, `python.exe controles.py`. Saída 0.

```text
Z3 5.4.1 | timeout=10000 ms/consulta | random_seed=0
original/sem-teto/cota/transfer/toda_entrada_respeita_teto: unsat (esperado unsat)
mutante/sem-teto/cota/transfer/toda_entrada_respeita_teto: sat (esperado sat)
...
indutiva/mercado/warp/mercado_sem_custodia: unsat (esperado unsat)
indutiva/mercado/warp/invariantes_de_mercado: unsat (esperado unsat)
106 consultas: {'sat': 33, 'unsat': 73} | divergências: 0
```

**E3** em `verification/z3`, `python.exe -m pytest -p no:cacheprovider --basetemp "$env:TEMP/codex-review-t4/pytest" .`. Saída 0.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0
collected 1030 items
...
...                                                                      [100%]
============================ 1030 passed in 20.99s ============================
```

**E4** em cópia de `contracts`, `npx hardhat test solidity`. Saída 0, 7 fuzz com 1.000 execuções e 18 invariantes com 64 execuções. Profundidade 50 na configuração.

```text
Compiled 18 Solidity files with solc 0.8.28 (evm target: cancun)
Running Solidity tests
...
    ✔ invariant_IssuanceAlwaysCovered() (runs: 64)

  189 passing
```

**E5** na mesma cópia, `npx hardhat test solidity --test-profile deep`. Saída 0, 7 fuzz com 10.000 execuções e 18 invariantes com 256 execuções. Profundidade 100, worker 1 e semente fixa na configuração. [Semente do perfil deep](../../contracts/hardhat.config.ts#L60)

```text
No contracts to compile
Running Solidity tests
...
  test/SettlementRollback.t.sol:SettlementRollbackTest
    ✔ testFuzz_RollbackAfterPaymentTokenFailure(uint128,uint128,bool) (runs: 10000)

  189 passing
```

**E6** na raiz, `node verification/mutantes-solidity.mjs --work "$env:TEMP/codex-review-t4/mutantes-isolated" --out "$env:TEMP/codex-review-t4/mutantes-isolated.json"`. Saída 0.

```text
Hardhat test solidity --test-profile default | cópia em diretório de trabalho temporário
original: exit=0 189 passing (25.082s)
motivo-trocado: morto exit=1 185 passing, 4 failing | falham: test/Fix1.t.sol:Fix1Test#test_MarketCannotBeCredentialedOrReceiveProjectTokens, test/Market.t.sol:MarketTest#test_Ineligible_BuyerWithoutCredential, test/Market.t.sol:MarketTest#test_Ineligible_FeeRecipientNotApproved, test/Policies.t.sol:PoliciesTest#test_RevertWhen_RecipientNotApproved
...
sem-validade-maxima: morto exit=1 188 passing, 1 failing | falham: test/Policies.t.sol:PoliciesTest#test_RevertWhen_CredentialExpiryInvalid
Mutantes mortos pela suíte Solidity: 8/8
```

Conferência independente com `python.exe "$env:TEMP/codex-review-t4/verifica-mutantes.py"`, saída 0. A contagem usa o bloco numerado de falhas explícitas em cada saída bruta. Para cada variante, o conjunto encontrado coincide com os testes verdes do original apontados como falhas pelo JSON e com os nomes do registro versionado. Os três mutantes destacados pela matriz (`sem-debito-allowance`, `sem-teto`, `sem-validade-maxima`) falharam somente em unitários nesta campanha. Os cinco testes de `sem-teto` foram os mesmos da matriz. A comparação final da cópia com os fontes originais deu seis arquivos com nomes e SHA-256 iguais.

```text
original: 189 testes com chave de suite
motivo-trocado 4 falhas explícitas, todas verdes no original, iguais à referência
replay-oraculo 2 falhas explícitas, todas verdes no original, iguais à referência
sem-carencia 5 falhas explícitas, todas verdes no original, iguais à referência
sem-cobertura 14 falhas explícitas, todas verdes no original, iguais à referência
sem-debito-allowance 2 falhas explícitas, todas verdes no original, iguais à referência
sem-perna-tarifa 13 falhas explícitas, todas verdes no original, iguais à referência
sem-teto 5 falhas explícitas, todas verdes no original, iguais à referência
sem-validade-maxima 1 falhas explícitas, todas verdes no original, iguais à referência
restauracao: 6 arquivos; nomes e SHA-256 iguais
```

**E7** na raiz, `powershell.exe -NoProfile -File verification/certora/check-local.ps1 -PythonHome <runtime local>`. Saída 0, 6 cenas e 8 mutantes.

```text
certora-cli 8.20.3
openjdk version "21.0.13.1" 2026-11-17 LTS
...
Version: 0.8.28+commit.7893614a.Windows.msvc
OpenZeppelin Contracts 5.6.1
PS> certoraRun ./verification/certora/currency.conf --packages @openzeppelin=verification/cache/certora-deps/@openzeppelin --compilation_steps_only
...
PS> certoraRun ./verification/certora/mutantes/sem-validade-maxima/mutant.conf --packages @openzeppelin=verification/cache/certora-deps/@openzeppelin --compilation_steps_only
...
exit=0
Certora local: 14/14 configurations passed.
```

**Varredura local** na raiz, `node scripts/check-secrets.mjs`. Saída 0. A mensagem Git de permissão sobre o arquivo global de ignore apareceu antes do total. Contagem anterior à criação do relatório.

```text
warning: unable to access 'C:\Users\Joao Victor/.config/git/ignore': Permission denied
Varredura local: 254 arquivos de texto, 0 linhas suspeitas.
```

**Diagnóstico independente**, `python.exe "$env:TEMP/codex-review-t4/diagnostico.py"` com o pacote Z3 acima e `verification/z3` no `PYTHONPATH`. Consultas adicionais fora das contagens E1–E3.

```text
cota reemissao-operador (violacao) unsat
cota exclusao inicial pode zerar allowance sat
cota resgate-papel (violacao) unsat
cota resgate-limita-trava (violacao) unsat
moeda reemissao-operador (violacao) unsat
moeda exclusao inicial pode zerar allowance sat
moeda resgate-papel (violacao) unsat
moeda resgate-limita-trava (violacao) unsat
testemunha deficit atual admite fotografia vencida sat
testemunha adicional sob deficit numerico e fotografia vigente sat
testemunha rotacao saudavel admite supply zero sat
revokeAttestation le relogio no efeito: True
```

## Afirmações confirmadas por reprodução

- E1: 918 consultas (328 `sat`, 590 `unsat`), zero divergências e zero `unknown`. Testemunhas de teto absoluto, cobertura global e tarifa com arredondamento produziram os valores citados.
- E2: 106 consultas (33 `sat`, 73 `unsat`), zero divergências e zero `unknown`. Os 18 pares sustentam 7/8 variantes no modelo.
- E3: 1.030 testes aprovados, sendo 918 consultas de propriedades, 106 controles e seis testes estruturais.
- E4/E5: 189 testes aprovados em cada perfil, incluindo sete fuzz e 18 invariantes, no escopo descrito linha a linha.
- E6: 8/8 variantes detectadas na suíte padrão. Todas as falhas explícitas correspondem a testes verdes no original e à referência. Os seis arquivos da cópia de fontes foram restaurados.
- E7: 14/14 configurações com `--compilation_steps_only`. Varredura local: 254 arquivos e zero linhas suspeitas, saída 0.
- `git diff --exit-code 4ef65d1 HEAD -- contracts/src contracts/test` retornou 0. A conferência em `4ef65d1` confirmou as âncoras Solidity da coluna Código.

## Afirmações não reproduzidas e motivo

- Certora Prover, resultados de regras, `satisfy`, sanidade e mortes CVL permanecem `não executada`. Nenhuma submissão ou checagem de conta/cobrança foi executada.
- A rodada local usou Python 3.12.14 porque o Python 3.12.10 associado à venv não estava acessível. As contagens E1–E3 e E7 coincidiram com a referência.
- Mutantes com perfil deep e contraste de semente para inferir o motivo de um mutante passar em determinado invariante não fazem parte dos resultados desta campanha. A ausência de falha em uma campanha, sem instrumentação das entradas tentadas, não demonstra a explicação de amostragem específica da matriz.
- As generalizações e lacunas sinalizadas em A1–A13 não se tornam reproduzidas por suítes verdes. A tabela por linha distingue fórmulas consultadas, casos amostrados e interpretação por leitura.
