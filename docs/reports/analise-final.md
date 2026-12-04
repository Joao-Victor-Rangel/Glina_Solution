# Relatório da análise final (2026-12-03)

**Branch:** `feat/analise-final`, criada a partir de `fix/certora-prover-classico` (`ae984e5`). Nada foi mesclado em `main`, nada foi implantado e nenhuma transação foi enviada. O custo consumido foi R$ 0,00: nenhum job no Prover e nenhuma chamada a LLM. As únicas chamadas de rede foram leituras `eth_getCode`/`eth_chainId` num RPC público da Sepolia.

**Atualização (branch `feat/experimento-llm`, a partir de `main` em `d80d167`).** As PRs #16 e #17 foram mescladas e implantadas. Esta rodada fez quatro coisas:

- rodou o modo `ia` da mesa com chamadas reais (`gpt-5-mini`);
- implementou e rodou o experimento de multiagentes coordenados;
- atualizou os números públicos;
- incluiu os relatórios no painel de auditoria.

O gasto com LLM foi aprovado pelo responsável até US$ 2 e está registrado nos `config.json` dos resultados: US$ 0,936 na mesa, US$ 0,007 no piloto de 3 casos e US$ 0,850 na coordenação (47 equipes). O total é de US$ 1,79, mais menos de US$ 0,02 nos testes manuais em produção na coordenação. Não houve job no Prover nem transação.

## Tarefas

| Tarefa | Status | Evidência e arquivos | Reprodução | Resultado | Limitações |
|---|---|---|---|---|---|
| §2 Viabilidade econômica (LTV, CAC, N_min, Pareto, sensibilidade) | concluída | [`research/analise-viabilidade-final.md`](../../research/analise-viabilidade-final.md); `economics/glina_econ/twin/viabilidade.py`; `economics/twin/config_viabilidade.json`; `economics/twin/out/viabilidade/`; `economics/tests/test_viabilidade.py` | `python -m glina_econ.twin.viabilidade --config twin/config_viabilidade.json --out twin/out/viabilidade` e `python -m pytest -q tests/test_viabilidade.py` (em `economics/`) | T200 central: déficit R$ 2.003,55/ciclo, N_min = 90 [87; 93] contra 34,55 atendidos; conservador inviável (LTV < CAC); otimista sustentável (N_min = 11); tarifa efetiva ≤ 2% em todas as políticas do contrato | dados 100% sintéticos; variação de um parâmetro por vez, sem Monte Carlo conjunto; N exógeno |
| §3 `lateFailureRollsBack` | concluída (triagem); regra continua sem prova | [`contraexemplos-final.md`](../reviews/contraexemplos-final.md); `contracts/test/LateFailureCounterexample.t.sol` | `npx hardhat test solidity test/LateFailureCounterexample.t.sol` | artefato da testemunha do harness; rollback concreto confirmado nas pernas 2 e 3 | causa exata da omissão de `trace.record(4)` no Prover não determinada |
| §3 `marketGovernance` e `wellFormedOffer` | concluída (triagem); sem prova | idem; `Market.t.sol:912` | `npx hardhat test solidity test/Market.t.sol` | artefato de modelo: imutável `currencyCodeHash` livre igual ao `codehash` de `address(0)` | correção da especificação proposta, não executada |
| §3 `attestationChecks` (confirmar afirmação) | concluída | idem; `contracts/test/SupplyOnlyFallback.t.sol` | `npx hardhat test solidity test/SupplyOnlyFallback.t.sol` | sobreaproximação confirmada no rastro (`totalRedeemed` livre = 2^255+1) e no teste concreto | idem |
| §3 `require` redundante na conservação | concluída (identificação) | seção própria em `contraexemplos-final.md` | leitura das saídas do job `e1a8e656` | hipótese de indução dispensável em 4 invariantes (só em alguns métodos), `requireInvariant` em blocos `preserved` e `init_state axiom` dos ghosts; nos outros 6 a premissa é necessária e só a base falha; sem premissa que esconda violação | contagem mantida pelo critério; reclassificar exige decisão humana |
| §3 Decompor lastro na emissão e `acceptIsAtomic` | pendente | — | — | — | exige jobs no Prover; franquia gratuita de dezembro não confirmada |
| §3 Mutantes `sem-cobertura` e `sem-perna-tarifa` | pendente | — | — | — | só depois de provar as regras-alvo |
| §3 Correspondência com o bytecode da Sepolia | concluída | `contracts/scripts/check-sepolia-bytecode.mjs`; `verification/sepolia-bytecode.json` | `node scripts/check-sepolia-bytecode.mjs --out ../verification/sepolia-bytecode.json` (em `contracts/`) | 8/8 implantações com runtime igual ao artefato (imutáveis mascarados) e metadados iguais; fontes e OpenZeppelin idênticos; mesmo solc e otimizador da Certora | correspondência de fonte e configuração com o Prover, não byte a byte; valores de imutáveis não conferidos |
| §3 Documentação e matriz | concluída | `docs/verificacao-formal.md`, `verification/matriz-evidencias.md`, `docs/reviews/contraexemplos-final.md` | — | classificações registradas sem alterar a contagem 94/161 | — |
| §4 Avaliação da mesa (baselines, LLM e coordenação) | concluída (uma rodada de LLM) | [`research/avaliacao-multiagentes.md`](../../research/avaliacao-multiagentes.md); `apps/api/experimentos/` (`avaliacao_multiagentes.py`, `avaliacao_llm.py`, `avaliacao_coordenacao.py`); `apps/api/tests/test_experimento_multiagentes.py`, `test_experimento_coordenacao.py` | comandos na seção "Reprodução" do documento (em `apps/api/`); os de LLM exigem a chave | 0 violações aceitas em 3.508 pedidos inválidos programáticos e em 1.261 do LLM. A regra fecha 100% dos viáveis com 0,50–0,69 do produto de Nash, e o LLM fecha 100% com 0,41, puxando o ganho para o vendedor, a US$ 0,0023 e 13 s por mesa. O coordenador do Escritório fecha 97% do máximo teórico sem estourar o teto (regra, 300 equipes), contra 38% de equipes estouradas sem coordenação e 58% do máximo na divisão fixa. Com agentes LLM em todas as mesas (47 equipes, US$ 0,85), o coordenador fecha 71 de 73 mesas possíveis, 0,97 do máximo, sem estourar. A regra fecha 72 nas mesmas equipes. Sem coordenação, 24 equipes estouram, e a divisão fixa fecha 0,51 do máximo. | um modelo, um par de estilos, uma rodada por caso; casos sintéticos; coordenação entre mesas, não dentro da mesa |
| §5 Usabilidade | parcial (só protocolo) | [`docs/validacao-usabilidade.md`](../validacao-usabilidade.md) | — | protocolo com 5 tarefas, métricas, consentimento e ficha | **validação humana pendente**; nenhum resultado |
| §6 Pitch e números | parcial | [`docs/numeros-banca.md`](../numeros-banca.md); `README.md` | comandos na nota | números conferidos; Z3 = 930 + 112, e não 918; 58,39% explicado como fração de regras provadas. Na atualização, a página inicial, o README e o painel de auditoria passaram a mostrar os números de 03/12 e os relatórios finais | duração do vídeo não confirmada; vídeo não editado |

O commit desta rodada está na branch `feat/analise-final`, e o hash aparece no `git log`.

## Testes executados nesta rodada

- Hardhat: 199 testes passando, no perfil padrão.
- Economia: 236 testes passando.
- API: 116 testes passando.
- Web: não reexecutada, porque não houve mudança.

Na atualização: Hardhat 199, economia 237, API 126 e web 97, todos passando. Na web, dois testes (sessão e mesa) passaram do limite padrão de 5 s nesta máquina, também em `main`. Com `--testTimeout 20000`, os 97 passam.

## Revisões independentes

Em 2026-12-03, três revisores independentes (agentes separados, um por análise, sem as conclusões fora dos arquivos) revisaram o commit `2f1298d`. Cada achado foi conferido nas saídas, nos rastros ou no código antes de qualquer mudança. Todos os achados conferidos foram corrigidos. Não houve revisão por Codex nem por pessoa.

1. **Triagem dos contraexemplos:** conclusão confirmada (nenhum defeito no contrato), assim como os valores dos rastros e o 8/8 da Sepolia. Corrigidos: a lista de premissas redundantes (4 invariantes, não 10, mais a classe dos `preserved`); a correção proposta de `marketGovernance`/`wellFormedOffer`, que precisa também de `runtimeCodeHash(0) != canonical`; os `satisfy` insatisfatíveis de `lateFailureRollsBack`; o teste concreto, que deixa de se chamar reprodução; as asserções do teste do oráculo; a evidência da configuração do solc; e duas frases de `numeros-banca.md`. O imutável `currencyCodeHash` na Sepolia foi conferido. [Seção da revisão](../reviews/contraexemplos-final.md#revisão-independente-2026-12-03)
2. **Viabilidade:** todos os números se reproduzem, e a saída da v2 se reproduz byte a byte. Corrigidos: a conclusão do otimista, que não depende de α; as duas escolhas de CAC não declaradas, agora com variantes nas tabelas (55, 40 ou cerca de 82 clientes além no central); α incluído no que medir; o nome da margem deslocada; a atribuição dos bloqueios; a explicação do Pareto; `situacao`, que podia imprimir "exige 0"; o rótulo 0,025 do tornado; e o teste de α, agora contra o `contrafactual.csv` da v2. [Seção da revisão](../../research/analise-viabilidade-final.md#revisão-independente)
3. **Mesa:** a contagem de pedidos inválidos subcontava (3.814 virou 3.508, por classe), o detector de vazamento e as bases das colunas foram refeitos, e o vazamento do limite pelo preço travado ficou documentado. [Seção da revisão](../../research/avaliacao-multiagentes.md#revisão-independente)

## Riscos em aberto

- **Lastro e atomicidade:** o lastro no instante da emissão e a atomicidade do aceite continuam sem prova no Prover, em timeout. Valem o modelo Z3, o fuzz e os testes concretos.
- **Viabilidade:** a conclusão de negócio depende de parâmetros sintéticos (retenção, contribuição, CAC e α) que não foram medidos.
- **Modo `ia` da mesa:** avaliado numa rodada com um modelo. O árbitro segurou todos os pedidos inválidos do LLM, mas o acordo do LLM ficou pior que o da regra, e o lance travado no limite tornou o limite público com mais frequência.

## Decisões que dependem de aprovação humana

1. **Prover:** usar a franquia gratuita de dezembro, se confirmada, para as correções de especificação propostas e para a decomposição das regras em timeout.
2. **Créditos de LLM:** decidir se vale repetir o modo `ia` com 3 repetições e os 9 pares de estilo (cerca de US$ 25) e se o lance acima do limite deve ser recusado em vez de travado.
3. **Critério de prova:** decidir se as regras com `require` redundante passam a contar como provadas.
4. **Usabilidade:** recrutar os cinco voluntários e aplicar o protocolo.
5. **Integração:** mesclar `feat/analise-final` (e `fix/certora-prover-classico`) em `main` e implantar a documentação.
