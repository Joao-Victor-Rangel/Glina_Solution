# Números para o pitch e a banca (conferidos em 2026-12-03)

Esta nota traz só números reexecutados ou lidos de transcrições versionadas no repositório. O vídeo do pitch não está no repositório, então **a duração (cerca de 2 min 17 s) e a versão final não foram confirmadas** e o vídeo não foi editado.

## Números conferidos

| Item | Valor | Fonte e comando |
|---|---|---|
| Testes Solidity (Hardhat, perfil padrão) | 199 passando | `npx hardhat test solidity` em `contracts/`. Os 194 anteriores mais os 5 desta rodada: rollback do contraexemplo e fallback do oráculo |
| Testes da economia (pytest) | 236 passando | `python -m pytest` em `economics/` |
| Testes da API (pytest) | 116 passando | `python -m pytest` em `apps/api/` |
| Testes da web | 91 (registrados em 28/11; não reexecutados, porque a web não mudou) | README |
| Modelo Z3 | 930 consultas (600 `unsat`, 330 `sat`) e 112 controles, 0 divergências | `verification/z3/resultado.txt` e `resultado-controles.txt` (T4 revisada) |
| Certora Prover clássico | 94 de 161 regras e invariantes provados (58,39%); 6 de 8 mutantes mortos | [rodada Prover-2](reviews/round-prover-2.md), jobs de 2026-11-29, franquia gratuita |
| Mutantes no Solidity e no Z3 | 8 de 8 e 7 de 8 detectados | [matriz de evidências](../verification/matriz-evidencias.md) |
| Contraexemplos analisados | 5 de 5 classificados, nenhum defeito no contrato | [triagem final](reviews/contraexemplos-final.md) |
| Implantações na Sepolia | 8 contratos, cujo runtime é igual aos artefatos dos fontes verificados | `node scripts/check-sepolia-bytecode.mjs` em `contracts/` |
| Viabilidade (cenário central, 200 bps) | 90 clientes novos por ciclo para empatar, contra 34,55 que o modelo atrai | [análise de viabilidade](../research/analise-viabilidade-final.md) |
| Mesa de negociação | 0 violações aceitas em 3.508 pedidos inválidos propostos (agentes sem LLM; o limite pode ficar público pelo preço travado) | [avaliação multiagentes](../research/avaliacao-multiagentes.md) |

## Como dizer os números

- **58,39%** é a fração de regras e invariantes CVL provados na rodada Prover-2 (94/161). Não é uma medida de segurança do sistema. As outras 67 estão sem prova: timeout ou sem término (no mercado, o job 5 parou no limite global e o job das pendentes provou 0 de 7), sanidade reprovada e contraexemplos triados como artefatos. O resultado das que não terminaram é desconhecido; não dizer que "não são falhas".
- **Z3:** a contagem atual é de 930 consultas mais 112 controles. As "918 checagens" do plano e do README são da integração de 28/11, anterior à T4 revisada.
- **Z3 × Prover:** o Z3 prova o modelo abstrato, e o Prover prova o bytecode. Não somar os dois.
- **Dados fictícios:** ativos, reservas, clientes e valores econômicos são fictícios ou sintéticos.
- **"439 testes" e "oito contratos":** são números antigos e não devem ser repetidos. Os atuais estão na tabela. São 8 implantações de 6 contratos-fonte, porque `TokenizedCurrency` foi implantado quatro vezes: BRL, EUR, GBP e USD.

## Texto sugerido para 15–20 s adicionais

Use o texto só se o vídeo final tiver espaço dentro dos 3 minutos.

> Além de rodar na blockchain de teste, provamos formalmente 94 de 161 regras sobre o código-fonte compilado em cenas de verificação, com checagens de sanidade, e o Prover detectou seis de oito mutantes. O modelo matemático passou por 930 consultas Z3 sem divergência. Os contraexemplos restantes foram analisados um a um, e nenhum revelou defeito no contrato. O Digital Twin mostra quando o mercado secundário se paga: com dados sintéticos, a tarifa sozinha não basta, e a viabilidade depende de retenção e aquisição de clientes.

## Pendente

- Confirmar a duração e a versão final do vídeo (responsável humano).
- A validação com usuários não foi feita. O [protocolo](validacao-usabilidade.md) está pronto, e nenhum resultado deve ser citado na banca até existir.
