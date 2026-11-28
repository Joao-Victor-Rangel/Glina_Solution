# Certora CVL

Os cinco `.conf` principais compilam Solidity e passam pelo verificador local de sintaxe e tipos CVL. Cada mutante tem um `.conf` separado. A [transcrição da rodada](../../docs/reviews/build-certora.md) registra os códigos de saída e a [matriz de verificação](../../docs/verificacao-formal.md) relaciona SPEC, Z3, Hardhat e CVL.

| Rótulo | Evidência necessária |
|---|---|
| `especificada` | Propriedade formulada com escopo e hipótese registrados. |
| `compila-local` | Código Solidity compilado e CVL aceito pelo typechecker em `--compilation_steps_only`. |
| `verificada-prover` | Resultado bem-sucedido do Prover para a regra, com configuração e hipóteses registradas. |
| `contraexemplo` | Violação observada com testemunha e identificação da ferramenta e do modelo. |

## Rodar localmente no Windows

A partir da raiz do repositório, com OpenZeppelin Contracts 5.6.1 instalado em `contracts/node_modules`, Certora CLI 8.20.3 em `verification/.venv`, Java 21 e solc 0.8.28 em `verification/.tools`.

```powershell
powershell.exe -NoProfile -File verification/certora/check-local.ps1
```

Se o launcher indicar `No Python at ...`, informe a pasta do Python 3.12 local que contém `python.exe`. O runner altera temporariamente o campo `home` de `pyvenv.cfg` e restaura o arquivo e as variáveis de processo ao sair.

```powershell
$python = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
powershell.exe -NoProfile -File verification/certora/check-local.ps1 -PythonHome $python
```

O runner remove `CERTORAKEY` do ambiente durante as chamadas locais, configura `JAVA_HOME` e `PATH` apenas no processo, imprime cada comando e seu código de saída e falha se algum `.conf` falhar. O modo `--compilation_steps_only` não resolve invariantes, regras `assert` ou testemunhas `satisfy`.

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

- **Ativos.** `RestrictedShare.spec` e `TokenizedCurrency.spec` importam as regras da base comum e do AccessControl. O vínculo `identity` resolve chamadas no `IdentityRegistry` real. O oráculo da moeda é mutável. As regras quantitativas de cobertura usam o oráculo real da cena e a equivalência de emissão cobre esse endereço e a configuração zero. Configurar um endereço com código é uma fronteira de confiança do admin raiz.
- **Contabilidade.** Os hooks do ERC-20 OZ 5.6.1 acompanham `_balances` por carteira e `_totalSupply`. A soma incremental e o mapa fantasma começam em zero por `init_state axiom`. O hook de leitura sincroniza o mapa fantasma com o saldo observado. A soma não negativa `usum` dá base para os limites por conta e para deltas matemáticos. As regras de fluxo ligam aumentos e reduções de supply a `issue` e `redeem`, com verificação do contador concreto de resgates da moeda.
- **Relógio.** Uma chamada e sua prévia usam o mesmo bloco. As testemunhas temporais avançam até a expiração sem escrita intermediária. A preservação da trava bruta usa o mesmo timestamp em pré e pós-estado e pressupõe avanço monótono entre transações. O getter da trava efetiva aplica o mínimo entre trava bruta e saldo. Uma trava bruta vencida pode exceder o saldo. A prévia de emissão omite o papel e a soma do prazo em `uint64`. A equivalência condiciona o sucesso a ambos.
- **Oráculo.** O summary substitui `ECDSA.tryRecoverCalldata` por um ghost determinístico indexado por digest e assinatura. Zero significa falha de recuperação. Assume a correspondência entre assinatura, digest e signatário. Comprimento, malleabilidade, segurança criptográfica e custódia real ficam fora do CVL. O código de produção ainda calcula o digest e consulta o papel do signatário. `OracleReference` testa a codificação EIP-712 e lê `block.chainid` em Solidity. A separação de domínios usa a hipótese de resistência a colisões do Keccak. `OracleReserveSubject` expõe três getters sem caminho de escrita pós-construção, exclusivamente na cena do oráculo e no seu mutante.
- **Mercado.** `AssetCurrency` (EUR) e `PaymentCurrency` (BRL) herdam a moeda de produção, sem sobrescrever sua lógica. As duas usam o registro real e `paymentToken` está vinculado ao BRL. `MarketReference` codifica os hashes esperados. A regra de aceite observa uma carteira arbitrária em ambos os tokens, os supplies e, no revert, allowances e status. A ausência de custódia vale para o fluxo do mercado partindo de saldo zero. Um envio direto a um mercado elegível ou emissão para ele pertence ao fluxo do token.
- **Chamadas externas.** `DISPATCHER(false)` mantém o fallback conservador para alvos fora da cena. As regras quantitativas fixam explicitamente os endereços relevantes. No achado ALTO da revisão do mercado, um admin podia listar um ativo que fingia entregar. As verificações de delta endurecem esse caminho. Um alvo arbitrário ainda pode imitar código de moeda e identidade, mentir em `balanceOf`, tocar terceiros ou introduzir callbacks. A regra principal cobre as duas implementações concretas. Os testes existentes exercitam falhas forçadas em pernas posteriores. [Registro da revisão R03-1](../../docs/review-log.md) · [Parecer R03, achado 1](../../docs/reviews/codex-r03.md)
- **Parâmetros de prova.** `rule_sanity: "basic"` em todos os arquivos. `parametric_contracts` limita cada regra `method f` e passo indutivo aos seletores do contrato principal. Os contratos auxiliares continuam disponíveis nas chamadas vinculadas. `optimistic_loop` e `loop_iter` estão ausentes. O CLI descreve o padrão como uma iteração para loops de comprimento variável e todas para loops de comprimento fixo. Um limite atingido deve ser inspecionado no Prover. A instrumentação de funções internas continua ativa para o summary ECDSA. Os source finders de variáveis locais foram desabilitados após `Stack too deep` em bytecode instrumentado.
- **Alcançabilidade.** As regras `reach*` contêm `satisfy` e os cenários encadeados executam chamadas reais do modelo. Estados iniciais de uma regra podem ser simbólicos, sujeitos aos `require` e invariantes invocados. A execução local ainda não confirmou testemunhas, base ou passo indutivo.

## Matriz de mutantes

As cópias preservam a API e têm uma alteração funcional por configuração. As importações foram ajustadas para sua localização. A tabela identifica as violações esperadas no Prover. O status local registra a compilação da versão mutada.

| Configuração em `mutantes/` | Alteração | Regra que deve acusar a violação | Estado |
|---|---|---|---|
| `sem-teto/mutant.conf` | Suprime o teto em entradas de cota. | `onlyMovementRoutes`, `transferChecks`, `delegatedChecks`, `issueChecks` | `compila-local` |
| `sem-carencia/mutant.conf` | Permite usar saldo em carência. | `transferChecks`, `delegatedChecks`, `activeRawLockPreserved` | `compila-local` |
| `sem-cobertura/mutant.conf` | Suprime a rejeição por reserva efetiva insuficiente. | `issueUsesLiveCoverage` | `compila-local` |
| `sem-perna-tarifa/mutant.conf` | Consome a oferta e confirma a liquidação sem a perna da tarifa positiva. | `acceptIsAtomic` | `compila-local` |
| `replay-oraculo/mutant.conf` | Aceita sequência igual à corrente. | `successfulSubmissionAdvancesSequence`, `attestationChecks`, `rejectReplay` | `compila-local` |
| `sem-validade-maxima/mutant.conf` | Retira a validade máxima de credencial. | `credentialIssuance` | `compila-local` |

Os mutantes de cota carregam o spec inteiro porque o seletor `rule` do CLI 8.20.3 não encontrou regras do spec importado na checagem inicial. Os outros quatro `.conf` selecionam as regras da matriz.

O registro expõe somente endereço, grupo opaco e validade nos parâmetros e eventos de credencial, com o sinal ativo no armazenamento. Essa inspeção é estrutural. O CVL não classifica o significado de valores escolhidos por usuários nem cobre correlação de endereços ou tratamento off-chain. [Esquema de credencial](../../contracts/src/IdentityRegistry.sol) · [Privacidade on-chain](../../docs/privacidade-onchain.md)
