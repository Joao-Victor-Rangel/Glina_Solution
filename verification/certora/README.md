# Certora CVL

As 14 configurações da rodada CVL-2 passaram na compilação e tipagem local. São seis cenas e oito variantes de cobertura, cada uma com um `.conf` próprio. A transcrição registra os códigos de saída e a matriz relaciona SPEC, Z3, Hardhat e CVL. [Rodada e transcrição](../../docs/reviews/round-cvl2.md) · [Matriz de verificação](../../docs/verificacao-formal.md)

| Rótulo | Evidência necessária |
|---|---|
| `especificada` | Propriedade formulada com escopo e hipótese registrados. |
| `compila-local` | Código Solidity compilado e CVL aceito pelo typechecker em `--compilation_steps_only`. |
| `verificada-prover` | Resultado bem-sucedido do Prover para a regra, com configuração e hipóteses registradas. |
| `contraexemplo` | Violação observada com testemunha e identificação da ferramenta e do modelo. |

## Preparar um clone limpo no Windows

Use Python 3.12, um JDK OpenJDK 21 para Windows e o binário nativo do solc 0.8.28. Para preparar a suíte offline, disponibilize os wheels do Certora CLI 8.20.3 e todas as suas dependências em um diretório local. Crie um venv novo na raiz do clone.

```powershell
py -3.12 -m venv verification/.venv
# $wheelhouse aponta para o diretório local dos wheels.
& verification/.venv/Scripts/python.exe -m pip install --no-index --find-links $wheelhouse 'certora-cli==8.20.3'
```

Coloque o JDK em `verification/.tools/jdk-21.0.13.1+2` e o compilador em `verification/.tools/solc.exe`. O checker espera encontrar `bin/java.exe` dentro dessa pasta do JDK. A única dependência Solidity usada pela checagem Certora é OpenZeppelin Contracts 5.6.1, fixada em `contracts/package-lock.json`. Com o cache npm já provisionado para o lockfile, execute `npm ci --prefix contracts --offline`. Para instalar somente o pacote necessário à checagem, use o arquivo local `contracts-5.6.1.tgz` correspondente à entrada do lockfile.

```powershell
# $ozArchive aponta para o arquivo local do pacote.
$ozSource = 'contracts/node_modules/@openzeppelin/contracts'
New-Item -ItemType Directory -Path $ozSource -Force | Out-Null
tar -xf $ozArchive --strip-components=1 -C $ozSource
```

## Rodar a checagem local

Na raiz do repositório, execute o checker após provisionar as ferramentas.

```powershell
powershell.exe -NoProfile -File verification/certora/check-local.ps1
```

Se um venv preexistente indicar `No Python at ...`, informe a pasta do Python 3.12 local que contém `python.exe`. O fallback altera temporariamente o campo `home` de `pyvenv.cfg` e restaura o arquivo e as variáveis de processo ao sair. Execute uma chamada de cada vez ao usar esse fallback.

```powershell
$python = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
powershell.exe -NoProfile -File verification/certora/check-local.ps1 -PythonHome $python
```

O runner remove `CERTORAKEY` do ambiente durante as chamadas locais, configura `JAVA_HOME` e `PATH` apenas no processo, confere as versões do CLI, do JDK, do solc e da OpenZeppelin e verifica a presença das 14 configurações esperadas. Imprime cada comando e seu código de saída, com erro se qualquer `.conf` falhar. O modo `--compilation_steps_only` compila e tipa as cenas. Invariantes, regras `assert` e testemunhas `satisfy` dependem do Prover.

O adaptador em `support/windows/sitecustomize.py` corrige caminhos do CLI 8.20.3 em memória. Ele normaliza metadados de imports CVL e chaves do solc, aceita letras de drive, preserva espaços nas chamadas do compilador e coloca os artefatos em `.certora_internal/`. O runner copia o pacote OpenZeppelin para a área ignorada `verification/.tools/certora-deps/` quando `node_modules` é uma junção. A cópia permite que o solc encontre os mesmos fontes dentro da raiz autorizada. Os pacotes do CLI, os JARs e os fontes de produção permanecem intactos.

## Submissão futura ao Prover

Quando houver acesso, execute uma configuração por chamada no Windows, com `CERTORAKEY` carregada no ambiente do processo. A submissão envia os fontes e pode gerar custo.

```powershell
powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config currency.conf
# Exemplo de configuração de mutante
powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config mutantes/sem-cobertura/mutant.conf
```

O script exige `-Confirm`, uma chave presente e um caminho de configuração dentro da árvore Certora. Ele também aceita `-PythonHome`. Registre o relatório de cada chamada, os resultados das testemunhas, os timeouts e os contraexemplos observados antes de atualizar o rótulo.

## Cenas e hipóteses

- **Ativos.** `RestrictedShare.spec` e `TokenizedCurrency.spec` importam as regras da base comum e do AccessControl. O vínculo `identity` resolve chamadas no `IdentityRegistry` real. A cena da moeda tem dois oráculos reais e um dublê que reverte. As regras de lastro leem a fotografia do oráculo selecionado e exercitam a troca com e sem fotografia vigente. Configurar um endereço com código é uma fronteira de confiança do admin raiz.
- **Contabilidade.** Os hooks do ERC-20 OZ 5.6.1 acompanham `_balances` por carteira e `_totalSupply`. A soma incremental e o mapa fantasma começam em zero por `init_state axiom`. A igualdade entre o mapa e o saldo concreto é uma invariante. A soma não negativa `usum` dá base para os limites por conta e para deltas matemáticos. As regras de fluxo ligam aumentos e reduções de supply a `issue` e `redeem` e verificam o contador concreto de resgates. `approve`, débito finito e preservação de allowance infinita têm pós-condições próprias.
- **Relógio e prévias.** Uma chamada e sua prévia usam o mesmo bloco. Os motivos (endereço, pausa, elegibilidade, jurisdição, saldo, carência, teto e allowance) têm ordem especificada. A preservação da trava bruta usa o mesmo timestamp em pré e pós-estado e pressupõe avanço monótono entre transações. O getter da trava efetiva usa o mínimo entre trava bruta e saldo. Uma trava bruta vencida pode exceder o saldo. `canIssue` avalia guardas do token e do lastro. A execução também depende do papel de emissor e da aritmética do prazo em `uint64`. A autorização de emissor é uma condição separada para a interface.
- **Oráculo.** O summary substitui `ECDSA.tryRecoverCalldata` por um ghost determinístico indexado por digest e assinatura. Zero significa falha de recuperação. Assume a correspondência entre assinatura, digest e signatário. Comprimento, malleabilidade, segurança criptográfica e custódia real ficam fora do CVL. O código de produção ainda calcula o digest e consulta o papel do signatário. `OracleReference` testa a codificação EIP-712 e lê `block.chainid` em Solidity. A separação de domínios usa a hipótese de resistência a colisões do Keccak. `OracleReserveSubject` expõe três getters sem caminho de escrita pós-construção, exclusivamente na cena do oráculo e no seu mutante.
- **Mercado com tokens reais.** `AssetCurrency` (EUR) e `PaymentCurrency` (BRL) compartilham o registro real. `MarketReference` codifica os hashes esperados e fornece a referência de listagem atual. As regras verificam slots, status pelo relógio, cancelamento, consumo único, cotação e ordem dos motivos da prévia. O aceite observa deltas, supplies e allowances para um par arbitrário e limita a tarifa por `maxFee` e pelo arredondamento para cima da taxa nominal máxima. Tarifa positiva tem mínimo de um centavo para bruto positivo. Sobre um bruto de um centavo, isso equivale a 100%. A ausência de custódia parte de saldo zero e cobre o fluxo do mercado.
- **Falhas tardias e SEC-1.** `settlement.conf` executa o mercado real com dublês de token. Uma chamada de controle completa as três pernas. Ghosts persistentes distinguem falha na segunda e na terceira, enquanto o ghost comum observa o rollback do recibo. A cena também declara um **contraexemplo esperado** para entrega medida com um `balanceOf` não conforme. O dispatcher dispõe dos dublês concretos. O fallback fora da cena limita conclusões sobre callbacks arbitrários. A futura regra de admissão de implementações depende da FIX-1. [Rodada CVL-2](../../docs/reviews/round-cvl2.md) · [Parecer R03, achado 1](../../docs/reviews/codex-r03.md)
- **Parâmetros de prova.** `currency.conf`, `market.conf` e `settlement.conf` usam `rule_sanity: "advanced"`. As demais cenas e variantes usam `"basic"`. `parametric_contracts` limita regras `method f` e passos indutivos aos seletores do contrato principal. Os contratos auxiliares continuam disponíveis nas chamadas vinculadas. `optimistic_loop` e `loop_iter` estão ausentes. Um limite atingido deve ser inspecionado no Prover. A instrumentação de funções internas continua ativa para o summary ECDSA. Os source finders de variáveis locais foram desabilitados após `Stack too deep` em bytecode instrumentado.
- **Alcançabilidade.** As regras `reach*` contêm `satisfy` e os cenários encadeados executam chamadas reais do modelo. Estados iniciais de uma regra podem ser simbólicos, sujeitos aos `require` e invariantes invocados. A execução local ainda não confirmou testemunhas, base ou passo indutivo.

## Matriz de mutantes

As cópias preservam a API e têm uma alteração funcional por configuração. As importações foram ajustadas para sua localização. A tabela identifica as violações esperadas no Prover. O status local registra a compilação da versão mutada.

| Configuração em `mutantes/` | Alteração | Regra que deve acusar a violação | Estado |
|---|---|---|---|
| `motivo-trocado/mutant.conf` | A prévia troca destinatário não aprovado por carência ativa. | `transferChecks`, `delegatedChecks` | `compila-local` |
| `sem-debito-allowance/mutant.conf` | Mantém a checagem de allowance suficiente e omite o débito finito. | `delegatedAllowanceDebit` | `compila-local` |
| `sem-teto/mutant.conf` | Suprime o teto em entradas de cota. | `onlyMovementRoutes`, `transferChecks`, `delegatedChecks`, `issueChecks` | `compila-local` |
| `sem-carencia/mutant.conf` | Permite usar saldo em carência. | `transferChecks`, `delegatedChecks`, `activeRawLockPreserved` | `compila-local` |
| `sem-cobertura/mutant.conf` | Suprime a rejeição por reserva efetiva insuficiente. | `issueUsesLiveCoverage` | `compila-local` |
| `sem-perna-tarifa/mutant.conf` | Consome a oferta e confirma a liquidação sem a perna da tarifa positiva. | `acceptIsAtomic` | `compila-local` |
| `replay-oraculo/mutant.conf` | Aceita sequência igual à corrente. | `successfulSubmissionAdvancesSequence`, `attestationChecks`, `rejectReplay` | `compila-local` |
| `sem-validade-maxima/mutant.conf` | Retira a validade máxima de credencial. | `credentialIssuance` | `compila-local` |

As quatro variantes de cota carregam o spec inteiro porque a seleção de regras importadas falhou com o CLI 8.20.3 na checagem inicial. As outras quatro selecionam as regras da matriz.

O registro expõe somente endereço, grupo opaco e validade nos parâmetros e eventos de credencial, com o sinal ativo no armazenamento. Essa inspeção é estrutural. O CVL não classifica o significado de valores escolhidos por usuários nem cobre correlação de endereços ou tratamento off-chain. [Esquema de credencial](../../contracts/src/IdentityRegistry.sol) · [Privacidade on-chain](../../docs/privacidade-onchain.md)
