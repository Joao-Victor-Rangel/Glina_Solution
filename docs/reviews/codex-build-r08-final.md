Implementei o R08 com benchmarks reproduzíveis, um baseline ERC20 da OpenZeppelin e o comando `npm run gas`. Os dois comandos de verificação passaram com **176 testes** cada, incluindo os 132 originais e 44 novos cenários. As 62 medições coincidiram entre as execuções.

**Maiores acréscimos absolutos sobre o ERC20 puro**

| Operação | Gas adicional | Acréscimo |
|---|---:|---:|
| Emissão com lastro para carteira zerada | 84.169 | 258,56% |
| Emissão sem lastro para carteira zerada | 65.484 | 201,16% |
| Três transferências delegadas com guardas, destinos zerados | 47.579 | 44,31% |

O aceite completo acrescentou **132.284 gas** sobre as três transferências ERC20 puras, incluindo as validações e atualizações do mercado. Os números medem execução interna no Hardhat local. A leitura conjunta de validade e grupo no registro ficou como proposta de otimização.

[Relatório com medições e saída dos testes](<C:/Users/Joao Victor/.openclaw/glina-r08/docs/reports/gas.md>) · [Revisão da implementação](<C:/Users/Joao Victor/.openclaw/glina-r08/docs/reviews/build-r08.md>)