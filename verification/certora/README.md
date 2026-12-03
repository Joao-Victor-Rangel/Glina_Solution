# Certora CVL

As 14 configurações da rodada CVL-2 passaram na compilação e tipagem local. São seis cenas e oito variantes de cobertura, cada uma com um `.conf` próprio. A transcrição registra os códigos de saída e a matriz relaciona SPEC, Z3, Hardhat e CVL. Em 2026-11-29, as seis cenas e seis mutantes rodaram no Certora Prover clássico, em duas rodadas. Desde a rodada Prover-2, `market-pendentes.conf` e `market-atomicidade.conf` repetem regras de `market.conf` com o mesmo spec, e a checagem local cobre 16 configurações. [Rodada e transcrição](../../docs/reviews/round-cvl2.md) · [Rodada Prover-1](../../docs/reviews/round-prover-1.md) · [Rodada Prover-2](../../docs/reviews/round-prover-2.md) · [Matriz de verificação](../../docs/verificacao-formal.md)

| Rótulo | Evidência necessária |
|---|---|
| `especificada` | Propriedade formulada com escopo e hipótese registrados. |
| `compila-local` | Código Solidity compilado e CVL aceito pelo typechecker em `--compilation_steps_only`. |
| `verificada-prover` | Resultado bem-sucedido do Prover para a regra, com sanidade sem falha e com configuração e hipóteses registradas. |
| `contraexemplo` | Violação observada com testemunha e identificação da ferramenta e do modelo. |
| `inconclusiva` | O Prover atingiu o limite de desenrolamento de laço ou de hash de `bytes` de tamanho simbólico, sem hipótese otimista. Não é prova nem contraexemplo. |
| `timeout` | O Prover esgotou o tempo da regra. |
| `sanidade` | A regra passou, mas a checagem de sanidade acusou prova vácua, asserção tautológica, `require` redundante ou invariante verdadeiro em qualquer estado. |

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

## Submissão ao Prover

Cada chamada envia os fontes de uma configuração. Confirme cobrança zero e aprovação escrita para a configuração e o commit antes de carregar `CERTORAKEY` no ambiente do processo. O formato de `-ApprovalFile` e a sequência de pré-checagens estão na [ordem de submissão](ordem-prover.md).

```powershell
powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config currency.conf -ApprovalFile $approval
```

O script exige `-Confirm`, `-ApprovalFile`, uma chave presente e um caminho de configuração dentro da árvore Certora. Ele também aceita `-PythonHome`. Registre o relatório de cada chamada, os resultados das testemunhas, os timeouts e os contraexemplos observados antes de atualizar o rótulo.

## Cenas e hipóteses

- **Ativos.** `RestrictedShare.spec` e `TokenizedCurrency.spec` importam as regras da base comum e do AccessControl e as ativam com `use rule` e `use invariant`. Sem `use`, o CVL não verifica regras importadas. As demais cenas importam `AccessControl.spec` sem `use`, e nelas essas regras não rodam. Desde a rodada Prover-2, as duas cenas verificam `RestrictedShareScene` e `TokenizedCurrencyScene` ([TokenScenes.sol](harness/TokenScenes.sol)), que herdam o contrato de produção e só fixam o nome e o símbolo do deploy. Com tamanho simbólico, a cópia das strings no construtor era um laço sem limite. O vínculo `identity` resolve chamadas no `IdentityRegistry` real. A cena da moeda tem dois oráculos reais e um dublê que reverte. As regras de lastro leem a fotografia do oráculo selecionado e exercitam a troca com e sem fotografia vigente. Configurar um endereço com código é uma fronteira de confiança do admin raiz.
- **Contabilidade.** Os hooks do ERC-20 OZ 5.6.1 acompanham `_balances` por carteira e `_totalSupply`. A soma incremental, o mapa fantasma e a soma `usum` do mapa começam em zero por `init_state axiom`. Os passos de `transfer`, `transferFrom`, `issue` e `redeem` dos invariantes de saldo exigem, por `requireInvariant`, `balanceHookMatchesStorage` das contas tocadas e `supplyEqualsTrackedSum`, invariantes do mesmo spec verificados no mesmo job. A igualdade entre o mapa e o saldo concreto é uma invariante. A soma não negativa `usum` dá base para os limites por conta e para deltas matemáticos. As regras de fluxo ligam aumentos e reduções de supply a `issue` e `redeem` e verificam o contador concreto de resgates. `approve`, débito finito e preservação de allowance infinita têm pós-condições próprias.
- **Relógio e prévias.** Uma chamada e sua prévia usam o mesmo bloco. Os motivos (endereço, pausa, elegibilidade, jurisdição, saldo, carência, teto e allowance) têm ordem especificada. A preservação da trava bruta usa o mesmo timestamp em pré e pós-estado e pressupõe avanço monótono entre transações: o passo exige `t ≤ e` entre a transação e a leitura. O getter da trava efetiva usa o mínimo entre trava bruta e saldo. Uma trava bruta vencida pode exceder o saldo. `canIssue` avalia guardas do token e do lastro. A execução também depende do papel de emissor e da aritmética do prazo em `uint64`. A autorização de emissor é uma condição separada para a interface.
- **Oráculo.** O summary substitui `ECDSA.tryRecoverCalldata` por um ghost determinístico indexado por digest e assinatura. Zero significa falha de recuperação. Como na OpenZeppelin 5.6.1, só assinaturas de 65 bytes recuperam signatário. Assume a correspondência entre assinatura, digest e signatário. Malleabilidade, segurança criptográfica e custódia real ficam fora do CVL. O código de produção ainda calcula o digest e consulta o papel do signatário. `OracleReference` testa a codificação EIP-712 e lê `block.chainid` em Solidity. O Prover não executa o construtor para os imutáveis do `EIP712` da OpenZeppelin. `deployedEip712()` exige o que o construtor grava (hashes de nome e versão, próprio endereço e separador do `chainid` em cache), com o `chainid` em cache livre. As leituras de `totalSupply`, `totalRedeemed` e `minCoverageBps` seguem o receptor: a moeda devolve o getter real, `SupplyOnlySubject` devolve valor livre nos getters que não tem, e um receptor desconhecido pode devolver qualquer valor ou reverter. Um `revert` dentro do summary não é capturado pelo `try/catch` do oráculo (job `33b85450`), por isso o getter ausente é modelado como leitura livre. A separação de domínios usa a hipótese de resistência a colisões do Keccak. `OracleReserveSubject` expõe três getters sem caminho de escrita pós-construção, exclusivamente na cena do oráculo e no seu mutante.
- **Mercado com tokens reais.** As instâncias de cena `AssetCurrency` e `PaymentCurrency` executam a lógica das moedas com registro compartilhado. `MarketReference` codifica os hashes e implementa a referência de admissão. Envio e aceite comparam os compromissos à cotação e verificam o teto efetivo de 2%. A regra de cotação mantém o testemunho do valor calculado quando a tarifa vigente torna uma proposta iliquidável. A custódia começa em saldo zero e exige exclusão na admissão. No cenário nominal, o hash imutável é simbólico para admitir instâncias de cena com metadados distintos. `struct_link` vincula `Offer.asset` a `AssetCurrency`, então as provas valem para ofertas do ativo da cena. O `SafeERC20` da OpenZeppelin 5.6.1 chama `transferFrom` em assembly; a entrada `unresolved external` envia essa chamada e os `balanceOf` de `_move` às implementações reais dos tokens da cena, com havoc como padrão para qualquer outro destino. Os testes EVM exercitam o hash concreto de produção.
- **Falhas tardias e SEC-1.** `settlement.conf` usa o mercado real com dublês. As regras de rollback e delta partem de um pré-estado de injeção com os dublês vinculados. As chamadas do `SafeERC20` usam a mesma entrada `unresolved external`, com `FaultAsset` e `FaultPayment`. Uma chamada de controle completa as três pernas e os ghosts distinguem falhas tardias do rollback do recibo. `rejectsNonconformingAssetAtAdmission` roda a API de produção com o hash canônico e afirma que o ativo não conforme é recusado na listagem. O teste Solidity também exercita a recusa de BRL não conforme no construtor.
- **Parâmetros de prova.** `currency.conf`, `market.conf` e `settlement.conf` usam `rule_sanity: "advanced"`. As demais cenas e variantes usam `"basic"`. `parametric_contracts` limita regras `method f` e passos indutivos aos seletores do contrato principal. Os contratos auxiliares continuam disponíveis nas chamadas vinculadas. `market.conf`, `settlement.conf` e `mutantes/sem-perna-tarifa` usam `loop_iter` 8 para o laço de `10 ** decimals` (`uint8`); as demais usam o padrão 1. `optimistic_loop`, `optimistic_hashing` e despacho otimista estão ausentes, então a condição de desenrolamento continua checada. Um limite atingido deve ser inspecionado no Prover. A instrumentação de funções internas continua ativa para o summary ECDSA. Os source finders de variáveis locais foram desabilitados após `Stack too deep` em bytecode instrumentado.
- **Alcançabilidade.** As regras `reach*` contêm `satisfy` e os cenários encadeados executam chamadas reais do modelo. Estados iniciais de uma regra podem ser simbólicos, sujeitos aos `require` e invariantes invocados. O resultado de cada testemunha no Prover está nas rodadas [Prover-1](../../docs/reviews/round-prover-1.md) e [Prover-2](../../docs/reviews/round-prover-2.md).

## Matriz de mutantes

As cópias preservam a API e têm uma alteração funcional por configuração. As importações foram ajustadas para sua localização. A tabela identifica as violações esperadas no Prover e o resultado das rodadas Prover-1 e Prover-2. Um mutante só é morto quando a regra-alvo é provada na cena original e violada no mutante.

| Configuração em `mutantes/` | Alteração | Regra que deve acusar a violação | Estado |
|---|---|---|---|
| `motivo-trocado/mutant.conf` | A prévia troca destinatário não aprovado por carência ativa. | `transferChecks`, `delegatedChecks` | **morto** na rodada 2 (`transferChecks`, `delegatedChecks`) |
| `sem-debito-allowance/mutant.conf` | Mantém a checagem de allowance suficiente e omite o débito finito. | `delegatedAllowanceDebit` | **morto** (`delegatedAllowanceDebit`) |
| `sem-teto/mutant.conf` | Suprime o teto em entradas de cota. | `onlyMovementRoutes`, `transferChecks`, `delegatedChecks`, `issueChecks` | **morto** (`issueChecks`, `issuePreviewEquivalence`) |
| `sem-carencia/mutant.conf` | Permite usar saldo em carência. | `transferChecks`, `delegatedChecks`, `activeRawLockPreserved` | **morto** na rodada 2 (as três regras) |
| `sem-cobertura/mutant.conf` | Suprime a rejeição por reserva efetiva insuficiente. | `issueUsesLiveCoverage` | não executada: alvo em timeout no original nas duas rodadas |
| `sem-perna-tarifa/mutant.conf` | Consome a oferta e confirma a liquidação sem a perna da tarifa positiva. | `acceptIsAtomic` | não executada: alvo violado por havoc no original na rodada 1 e em timeout na rodada 2 |
| `replay-oraculo/mutant.conf` | Aceita sequência igual à corrente. | `successfulSubmissionAdvancesSequence`, `attestationChecks`, `rejectReplay` | **morto** na rodada 2 (`rejectReplay`, `successfulSubmissionAdvancesSequence`; `attestationChecks` já era violada no original) |
| `sem-validade-maxima/mutant.conf` | Retira a validade máxima de credencial. | `credentialIssuance` | **morto** (`credentialIssuance`) |

As quatro variantes de cota carregam o spec inteiro porque a seleção de regras importadas falhou com o CLI 8.20.3 na checagem inicial. As outras quatro selecionam as regras da matriz. Em `sem-teto`, só `issueChecks` e `issuePreviewEquivalence` mudaram de status; `onlyMovementRoutes`, `transferChecks` e `delegatedChecks` já eram violadas no original.

O registro expõe somente endereço, grupo opaco e validade nos parâmetros e eventos de credencial, com o sinal ativo no armazenamento. Essa inspeção é estrutural. O CVL não classifica o significado de valores escolhidos por usuários nem cobre correlação de endereços ou tratamento off-chain. [Esquema de credencial](../../contracts/src/IdentityRegistry.sol) · [Privacidade on-chain](../../docs/privacidade-onchain.md)
