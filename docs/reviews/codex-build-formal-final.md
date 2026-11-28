Implementei a validação formal e a campanha ampliada sem alterar `contracts/src`.

- **Z3:** 812 consultas com os resultados esperados, sendo 524 `unsat` e 288 `sat`. No modelo abstrato, as provas cobrem conservação, emissão líquida, travas ativas, elegibilidade, teto nas entradas, lastro após emissão, atomicidade, replay e termos congelados.
- **Hardhat:** 176 testes passaram na suíte original. Os perfis padrão e ampliado passaram com 180 testes cada. O ampliado executou 70.000 casos de fuzz e reportou 256 sequências por invariante, com profundidade configurada de 100, em 23,89 s.
- **Certora:** specs e configurações entregues. A execução e a checagem de tipos CVL aguardam acesso.

**Achado de baixa severidade:** o limite de 2% vale para a taxa nominal. O Z3 e um teste Solidity confirmaram que, com bruto de 1 centavo e `maxFee = 1`, a tarifa arredondada é de 1 centavo, ou 100% do bruto. O modelo também encontrou uma divergência teórica entre `canIssue` e a execução perto do limite de `uint64` do relógio.

O pytest usou temporariamente um Python 3.12 local com os pacotes da `.venv`. A configuração original foi restaurada.

[Matriz e evidências](<C:/Users/Joao Victor/.openclaw/glina-formal/docs/verificacao-formal.md>) · [Relatório para revisão](<C:/Users/Joao Victor/.openclaw/glina-formal/docs/reviews/build-formal.md>)