# Rodada build-formal

Implementação pelo Codex sobre `e6bcd6e`. Revisão adversarial pelo Claude pendente. O trabalho foi local, sem alterações em `contracts/src`.

## Entregáveis

- [Modelo Z3](../../verification/z3/modelo.py), [obrigações](../../verification/z3/propriedades.py) e [pytest](../../verification/z3/test_propriedades.py) com base, passos, testemunhas e mutações. A relação com cada ponto de decisão em Solidity está na [correspondência](../../verification/z3/correspondencia.md).
- [Specs CVL e configurações](../../verification/certora/README.md) para cota, moeda, lastro, registro e mercado. Certora **não executado**, acesso pendente.
- [Perfis Hardhat](../../contracts/hardhat.config.ts), [invariante de trava ativa](../../contracts/test/Invariant.t.sol), [conservação em várias carteiras USD](../../contracts/test/Reserve.t.sol), [fuzz de rollback](../../contracts/test/SettlementRollback.t.sol) e [teste dirigido de tarifa](../../contracts/test/Market.t.sol).
- [Matriz de propriedades, comandos e resultados](../verificacao-formal.md) e [saída integral do Z3](../../verification/z3/resultado.txt).

## Resultados para revisão

| Propriedade | Resultado |
|---|---|
| Conservação, emissão líquida, trava ativa | Base e passos em Ω com negações `unsat`. A suíte Hardhat amostrou cota, USD e o par de moedas da liquidação. |
| Credenciais, jurisdição, pausa, carência e teto | Guardas de transferências, emissão e pernas de liquidação validadas no modelo. Hardhat amostrou os caminhos comuns e testou a saída administrativa durante revogação. |
| Reserva, sequência e governança | O modelo preserva cobertura após emissão, reavalia validade e permite informar déficit. Replay da sequência e limites de política têm negações `unsat`. Solidity amostrou atestações, expiração, resgate e operações concorrentes. |
| Liquidação, termos e replay | Commit ou rollback no modelo para uma oferta e duas propostas. Hardhat amostrou falha na segunda e na terceira perna, verificou saldos, allowances e estados antes de tentar de novo e exercitou os testes preexistentes com tokens adversariais. |
| Tarifa | Teto nominal de 200 bps, `maxFee` e a cota de arredondamento foram provados no modelo. O limite efetivo de 2% tem contraexemplo confirmado em Solidity. |
| Privacidade e vinculação criptográfica | A estrutura registra somente os campos públicos previstos para credencial. Domínio de atestado e hashes têm testes dirigidos. A prova semântica de privacidade e a verificação criptográfica ficam fora do modelo. |

```text
812 consultas: {'sat': 288, 'unsat': 524} | divergências: 0
============================ 812 passed in 11.88s =============================
176 passing
180 passing
180 passing
```

Os três totais Solidity são, em ordem, o baseline, o perfil padrão final e o deep final. O deep realizou 70.000 exemplos de fuzz, reportou 256 runs por invariante com profundidade configurada 100 e terminou em 23,89 s.

## Contraexemplos e decisões pendentes

**F-01 · Baixa · Taxa efetiva acima de 2%.** O teto do contrato limita a taxa nominal a 200 bps. A regra de arredondamento por centavo já estava registrada na revisão R03. Com 1 centavo de bruto, 200 bps e `maxFee = 1`, é cobrado 1 centavo de tarifa, isto é, 100% do bruto. O teste `test_Fee_NominalLimitWithOneCentGross` configura 200 bps, publica uma unidade mínima a preço 100, recebe proposta com `maxFee = 1`, aprova a unidade de ativo e 2 centavos de BRL, liquida e observa 1 centavo recebido pela tesouraria. O solver retorna `sat` para a mesma configuração. A decisão humana é definir se a regra do produto exige 2% efetivos ou aceita o teto nominal com arredondamento.

**F-02 · Informativa · Pré-validação além do horizonte operacional.** A consulta de emissão verifica política e lastro antes da soma da trava, que ocorre na execução em `uint64`. No modelo, com `now = 18446744073709551614` e carência de 2 segundos, o Z3 encontra `canIssue` positivo e execução desabilitada mesmo com papel. Esse caso foi avaliado no modelo. A equivalência do ADR tem como premissa que o prazo final cabe em `uint64`.

Os seguintes resultados `sat` esclarecem a formulação das propriedades da SPEC 3.2. Eles descrevem mudanças de estado previstas pela política.

- Teto reduzido de 10 para 5 com saldo 10. O saldo fica na carteira e a regra bloqueia novas entradas.
- Credencial expira exatamente no novo horário e o saldo permanece. A elegibilidade vale no instante de cada operação.
- Trava bruta de 1 já vencida pode permanecer após uma transferência que esvazia o saldo. A invariante usa a trava ativa.
- Atestação reduz R efetiva de 10 para 5 com supply 10 e k = 1. A atualização entra e a emissão fica restrita.

O modelo restringe carteiras, grupos e ordens, abstrai chamadas externas e assume a semântica de rollback da EVM. Vale revisar esses limites antes de ampliar a conclusão para outros tokens listados. Propostas congelam valores `uint32` e a comparação no aceite usa igualdade de números. Depois de uma volta completa, uma versão se repete. O Prover ainda precisa validar os vínculos dos scenes e a não vacuidade das regras CVL.
