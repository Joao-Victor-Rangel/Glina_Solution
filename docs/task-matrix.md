# Matriz de tarefas R01–R11

Status: `feito` so quando ha evidencia reproduzivel (comando + saida). `parcial` = codigo existe mas falta evidencia ou parte do aceite.

| ID | Entrega | Criterio de aceite | Depende de | Status | Evidencia |
|---|---|---|---|---|---|
| R01 | Compliance no proprio ativo, 4 politicas | Teste positivo e negativo por politica, em transfer, transferFrom, emissao | — | feito (local) | `contracts/test/Policies.t.sol`; `npx hardhat test solidity` |
| R02 | Transferencia direta autorizada | Hash de sucesso e de falha minerada em Sepolia | R01, deploy aprovado | pendente | — |
| R03 | Mercado cambial: oferta, proposta, aceite, historico | Fluxo completo entre duas carteiras, liquidacao atomica | R01 | feito (local) | `contracts/src/SecondaryMarket.sol`; `test_SpecExample_HappyPath` (100 EUR a 5,85: comprador paga 590,85); revisao R03-1 |
| R04 | Formacao de preco transparente | Memoria de calculo com spread, penalidade, desagio; exemplo 6.1 reproduzido | — | feito (local) | `economics/glina_econ/pricing.py`; `economics/tests/test_pricing.py` reproduz o exemplo 6.1; `economics\.venv\Scripts\python -m pytest` → 129 passed; revisao R04 |
| R05 | Explicacoes em portugues e privacidade | Cada `Reason`/erro mapeado para texto + acao; nenhum dado civil on-chain | R01 | parcial (catalogo e API prontos, falta UI web) | `apps/api/glina_api/explicacoes.py` (16 Reason + 49 erros, seletores do fonte); `docs/privacidade-onchain.md`; `apps/api` pytest → 60 passed |
| R06 | Testes, fuzzing, invariantes | Relatorios reproduziveis com versao, sementes e numero de execucoes | R01 | parcial | fuzz 1000 runs; 4 invariantes 64x50 |
| R07 | Administracao parametrizavel e segura | Gestor altera politica; usuario comum nao; limites e versao | R01 | parcial | `test_RevertWhen_NonAdminSetsPolicy`, `test_PolicyVersionIncrements` |
| R08 | Eficiencia de gas | Relatorio por operacao com baseline | R01, R03 | feito (local) | `npm run gas` → `docs/reports/gas.md` (baseline ERC20 OZ); 176 testes Solidity |
| R09 | Simulacao economica e novos clientes | Cenarios A/B/C pareados, sensibilidade, CSV bruto | R04 | feito (local, dados sinteticos) | `python -m glina_econ.twin --config twin/config_default.json`; CSV em `economics/twin/out/default/`; `research/twin-resultados.md`; 142 pytest |
| R10 | Lastro, atestacoes, bloqueio de emissao | Emissao falha apos deficit ou atestacao vencida | R01 (hook `_beforeIssue`) | feito (local) | `contracts/test/Reserve.t.sol`; exemplo SPEC 5 (5000,00 passa, 5000,01 falha); revisao R10-1 |
| R11 | Entrega publica e documentacao | Link, README, licencas, limitacoes, video | todos | pendente | — |

## Ordem de trabalho (SPEC secao 11)
1. 28/11 — R01 + base de R05/R06/R07.
2. 29/11 — R03 (mercado) + interface minima.
3. 30/11 — R02 (deploy de teste, com aprovacao), fuzz ampliado, governanca.
4. 01/12 — R10 (lastro) + R04 (precos).
5. 02/12 — R09 (Digital Twin), UX, integracao.
6. 03/12 — correcoes, documentacao, video (R11).
