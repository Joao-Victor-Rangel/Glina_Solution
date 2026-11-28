Os **11 arquivos `.conf`** retornaram código 0 com `certoraRun --compilation_steps_only`. Todas as configurações estão em `compila-local`. As regras, as testemunhas `satisfy` e a detecção dos mutantes ainda dependem do Prover.

| Contrato | Configuração | Regras de asserção | `satisfy` | Invariantes | Status |
|---|---|---:|---:|---:|---|
| `TokenizedCurrency` | `currency.conf` | 17 | 13 | 9 | `compila-local` |
| `RestrictedShare` | `share.conf` | 12 | 7 | 7 | `compila-local` |
| `SecondaryMarket` | `market.conf` | 12 | 8 | 5 | `compila-local` |
| `ReserveOracle` | `oracle.conf` | 12 | 6 | 2 | `compila-local` |
| `IdentityRegistry` | `identity.conf` | 6 | 4 | 2 | `compila-local` |

Os seis mutantes também estão em `compila-local`: `sem-teto`, `sem-carencia`, `sem-cobertura`, `sem-perna-tarifa`, `replay-oraculo` e `sem-validade-maxima`.

A equivalência de `canIssue` considera o papel de emissor e o limite do prazo em `uint64`. A liquidação usa os tokens reais do projeto, com ausência de custódia especificada para o fluxo do mercado a partir de saldo zero. O oráculo usa um modelo abstrato de recuperação ECDSA.

A execução foi offline, sem chave, commit ou push. `contracts/src` permaneceu intacto. `check-local.ps1` executa a matriz completa. As duas guardas de `run-cloud.ps1` foram testadas localmente e recusaram a execução sem `-Confirm` ou sem `CERTORAKEY`.

[Saídas integrais e decisões](<C:/Users/Joao Victor/.openclaw/glina-formal/docs/reviews/build-certora.md>) · [Matriz SPEC × Z3 × Hardhat × CVL](<C:/Users/Joao Victor/.openclaw/glina-formal/docs/verificacao-formal.md>) · [Instruções e matriz de mutantes](<C:/Users/Joao Victor/.openclaw/glina-formal/verification/certora/README.md>)