# Implementação R08 — Eficiência de gas

O relatório reproduzível contém versões, configuração do compilador, commit base, resultados por cenário e a saída integral dos testes. [Relatório de gas](../reports/gas.md)

## Arquivos

- [PureERC20.sol](../../contracts/test/gas/PureERC20.sol) expõe `_mint` e `_burn` do ERC20 da OpenZeppelin e define o operador auxiliar das três transferências delegadas.
- [Gas.t.sol](../../contracts/test/Gas.t.sol) mede tokens, registro, oráculo e mercado. Os testes verificam os retornos ou o estado resultante depois das chamadas medidas.
- [gas-report.mjs](../../contracts/scripts/gas-report.mjs) executa a suíte local, valida a presença de cada amostra e calcula as diferenças contra os baselines.
- [package.json](../../contracts/package.json) registra `npm run gas`.

## Metodologia

Cada medida usa `gasleft()` imediatamente antes e depois da chamada interna. O `setUp` prepara credenciais, aprovações, saldos, atestações e ordens. Nas comparações com o ERC20 puro, as movimentações usam os mesmos saldos, valores e allowances. As cotas e as moedas também usam a mesma política nos testes diretos para facilitar a comparação da emissão com e sem lastro.

O aceite mede o fluxo integral com três pernas. Um operador auxiliar executa as mesmas três chamadas de `transferFrom` em moedas com guardas e em tokens OZ. Esse controle mede o acréscimo das transferências sem incluir a lógica das ordens. No aceite, a pré-validação aquece acessos que a movimentação usa depois, de modo que a diferença entre os dois caminhos representa um custo líquido.

## Resultados selecionados

| Operação | Estado inicial | Gas interno | Baseline OZ | Diferença |
| --- | --- | ---: | ---: | ---: |
| Transferência de cota | Destino zerado | 56.069 | 32.942 | +23.127 |
| Transferência delegada de moeda | Destino com saldo | 44.764 | 21.503 | +23.261 |
| Emissão sem lastro | Destino zerado | 98.037 | 32.553 | +65.484 |
| Emissão com lastro | Destino zerado | 116.722 | 32.553 | +84.169 |
| Emissão com lastro | Destino com saldo | 62.462 | 15.453 | +47.009 |
| Resgate parcial de moeda | Primeiro resgate | 47.429 | 15.556 | +31.873 |
| Atualização de política da cota | Campos preenchidos | 28.113 | — | — |
| Emissão / revogação de credencial | Nova / presente | 30.038 / 11.858 | — | — |
| Submissão de atestação | Primeira / renovação | 78.248 / 44.048 | — | — |
| Publicação de oferta / envio de proposta | Primeiros registros | 110.945 / 149.364 | — | — |
| Três transferências delegadas de moedas | Três destinos zerados | 154.958 | 107.379 | +47.579 |
| Aceite e liquidação | Três destinos zerados | 239.663 | 107.379 | +132.284 |
| Aceite e liquidação | Três destinos com saldo | 188.363 | 56.079 | +132.284 |
| `canTransfer` / `canTransferFrom` / `canIssue` da moeda | Destino com saldo | 30.762 / 33.318 / 40.068 | — | — |

## Otimização

A rodada preservou os contratos de produção. A proposta é ler validade e grupo em uma única chamada ao registro por carteira. O ganho depende do código gerado e precisa ser medido com o mesmo benchmark. A variante deve passar pela suíte original e preservar a ordem dos códigos `Reason`.

## Limitações

- A medição usa o Hardhat local. Um recibo na Sepolia inclui gas intrínseco, calldata e os reembolsos aplicáveis, sob as regras do fork ativo. O custo em ETH depende também do preço efetivo do gas.
- Saldos zerados ou existentes descrevem a mudança de valor do slot. O aquecimento da EVM depende dos acessos anteriores na mesma transação, como nas duas pernas em BRL. Os valores das views incluem uma chamada interna. A consulta `eth_call` é executada pelo nó.
- O resultado cobre os caminhos bem-sucedidos e a política escolhida. A emissão parte de supply positivo. O resgate da moeda parte de contador zero. A atestação medida mantém a cobertura válida. Outros caminhos podem consumir gas diferente.

## Verificação

Antes da implementação, `npx hardhat test solidity` retornou `132 passing`. Depois da implementação, o mesmo comando e `npm run gas` retornaram `176 passing`, incluindo os 44 cenários de gas.

Trecho da execução de `npx hardhat test solidity`

```text
Compiled 1 Solidity file with solc 0.8.28 (evm target: cancun)
```

```text
  176 passing
```

Trecho da execução de `npm run gas`

```text
  176 passing

Relatório gerado em docs/reports/gas.md
```
