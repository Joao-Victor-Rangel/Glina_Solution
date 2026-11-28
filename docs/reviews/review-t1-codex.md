# Revisão independente T1 — prontidão Sepolia

Commit revisado `67a7ab91ddc78bd04060794df26322acd56176b9`, branch `feat/p0-sepolia-readiness`, base `3d703bc`. **2 bloqueiam Sepolia, 5 a corrigir antes da entrega e 2 observações.** O fluxo local passou. Os dois bloqueadores afetam, respectivamente, o deploy e a demonstração em Sepolia.

## Resultado das verificações

| Comando | Código de saída | Resultado |
|---|---:|---|
| `npm run build` | 0 | 18 fontes compiladas com solc 0.8.28, EVM Cancun. |
| `node scripts/check-deploy.ts` | 0 | Oito contratos, políticas v1, papéis previstos, oráculo e mercado conferidos. |
| `node scripts/demo-market.ts` | 0 | EUR, 15 transações após o deploy, bruto 58.500 e tarifa 585 em centavos de BRL. |
| `node scripts/demo-market.ts --asset=USD` | 0 | USD, mesmos 15 passos e valores. |
| `node scripts/demo-market.ts --asset=GBP` | 0 | GBP, mesmos 15 passos e valores. |
| `node scripts/manifest.ts` | 0 | Manifesto local com oito endereços distintos e oito codehashes. |
| `node scripts/manifest.ts --web` | 1 | Recusa esperada antes de criar a conexão. |
| `node scripts/smoke-sepolia.ts` | 0 | R02 local, uma transferência bem-sucedida e uma revertida, ambas mineradas. |
| `npx hardhat test solidity` | 0 | 194 testes passaram. |
| `node scripts/check-secrets.mjs` | 0 | 308 arquivos de texto, zero linhas suspeitas. |
| `npx vitest run` | 0 | 56 testes em seis arquivos, incluindo o caso do manifesto vazio. |

- **Deploy.** O módulo constrói BRL, EUR, USD e GBP com os respectivos códigos, símbolos e parâmetros de política, e configura o mesmo oráculo e o mesmo piso de cobertura em cada moeda. O módulo lista EUR, USD e GBP e exclui o mercado permanentemente do registro. Na EDR, os papéis atribuídos ficaram nas carteiras previstas e o bootstrap perdeu os seus. Os oito endereços são distintos. O ensaio mediu 83 transações bem-sucedidas e 21.085.590 gas, equivalentes a **0,4217118 SepoliaETH a 20 gwei**. A base mediu 55 transações e 14.976.362 gas nesta revisão. [GlinaNexus.ts:23](../../contracts/ignition/modules/GlinaNexus.ts#L23) · [GlinaNexus.ts:44](../../contracts/ignition/modules/GlinaNexus.ts#L44)
- **Checagem.** As quatro moedas passam pelos mesmos laços de código de moeda, bytecode, identidade, papéis conhecidos, política, oráculo, cobertura e saldo do mercado. A credencial é conferida uma vez no registro compartilhado e a emissão para o mercado é exercitada em cada token. As verificações de listagem exigem EUR, USD e GBP listados e BRL e a cota deslistados. O achado 5 delimita o alcance dessa checagem. [check-deployment.ts:16](../../contracts/scripts/lib/check-deployment.ts#L16) · [check-deployment.ts:33](../../contracts/scripts/lib/check-deployment.ts#L33)
- **Demonstração.** A interseção das máscaras inclui o grupo usado para vendedor, comprador e tesouraria. A demonstração atesta antes de emitir, usando o domínio `Glina ReserveOracle` v1, chain ID e endereço do oráculo, e os seis campos com os tipos Solidity correspondentes. Usa `sequence = anterior + 1` por moeda e o timestamp do bloco mais recente para `issuedAt`. O contrato admite timestamps iguais e recusa regressão. O caminho sequencial local aceitou as atestações. As fórmulas arredondam para cima cobertura, bruto e tarifa, e a proposta usa `maxFee` igual à tarifa calculada e os compromissos atuais. A oferta e o aceite usam os hashes da oferta e dos termos. [demo-market.ts:83](../../contracts/scripts/demo-market.ts#L83) · [demo-market.ts:120](../../contracts/scripts/demo-market.ts#L120) · [demo-market.ts:190](../../contracts/scripts/demo-market.ts#L190) · [ReserveOracle.sol:205](../../contracts/src/ReserveOracle.sol#L205) · [SecondaryMarket.sol:535](../../contracts/src/SecondaryMarket.sol#L535)
- **Resultados do negócio.** Nos três ativos, o aceite debitou 10.000 unidades mínimas do vendedor e creditou o comprador, debitou 59.085 centavos do comprador, creditou 58.500 ao vendedor e 585 à tesouraria, e deixou o mercado zerado. Cada aceite registrou um `Settled`. A atestação do ativo passou pelas sequências 1, 2 e 3. A reserva de 9.999 contra 10.000 exigidos gerou `ReserveDeficit` e `canIssue = [false, 15]`. A emissão com gas explícito minerou como `reverted` no bloco 97, com 65.742 gas e oferta total igual antes e depois segundo a asserção. A atestação seguinte registrou `ReserveRestored` e `canIssue = [true, 0]`. A restauração foi demonstrada via pré-validação da emissão. [demo-market.ts:146](../../contracts/scripts/demo-market.ts#L146) · [demo-market.ts:163](../../contracts/scripts/demo-market.ts#L163) · [TokenizedCurrency.sol:115](../../contracts/src/TokenizedCurrency.sol#L115)
- **Controle de rede.** O modo padrão cria explicitamente a rede em processo, verifica chain ID 31337 e permite o recibo revertido. O deploy, o smoke e a demonstração remotos exigem TTY. A demonstração usa `sepoliaDemo` e exige signatários para registrador, emissor, atestador e as duas partes. Ela compara as partes com o deployer, os papéis configurados, a tesouraria e as 20 contas públicas da simulação, com endereços das partes normalizados. O gate solicita `ENVIAR` em cada `eth_sendTransaction` ou `eth_sendRawTransaction`, bloqueia esses envios em `sepoliaRead` e rejeita as sete variáveis de chave privada, inclusive as três novas. A confirmação do manifesto habilita leitura e valida chain ID 11155111. [deployment.ts:32](../../contracts/scripts/lib/deployment.ts#L32) · [hardhat.config.ts:28](../../contracts/hardhat.config.ts#L28) · [demo-market.ts:19](../../contracts/scripts/demo-market.ts#L19) · [network-gate.ts:38](../../contracts/scripts/lib/network-gate.ts#L38)
- **Manifesto e consumo web.** As gravações vêm após `checkDeployment`. O formato web tem `chainId` numérico e as oito chaves que o consumidor conhece. Com dados locais em memória, o consumidor aceitou oito endereços distintos em um objeto sintético com chain ID 11155111 e recusou um endereço duplicado e a chain 31337. O manifesto vazio real passou pelo Vitest e por `check-public-config.mjs`. A proveniência do verificador e do bloco tem a limitação do achado 6. [manifest.ts:15](../../contracts/scripts/manifest.ts#L15) · [manifest.ts:45](../../contracts/scripts/manifest.ts#L45) · [deployment-config.ts:4](../../apps/web/src/deployment-config.ts#L4) · [check-public-config.mjs:3](../../apps/web/scripts/check-public-config.mjs#L3)
- **CI e docs.** O job de contratos roda checagem, demo EUR, manifesto e smoke sem os parâmetros remotos ou segredos, após a instalação e a build. O exemplo, o README e o roteiro usam os nomes e comandos esperados. O custo estimado está coerente com a medição local. O achado 9 detalha os pontos de documentação e cobertura de CI. [ci.yml:26](../../.github/workflows/ci.yml#L26) · [.env.example:8](../../.env.example#L8) · [README.md:27](../../README.md#L27) · [integracao-servicos.md:71](../integracao-servicos.md#L71) · [t1-sepolia-readiness.md:18](../reports/t1-sepolia-readiness.md#L18)

## Achados

1. **Bloqueia Sepolia — a comparação literal de endereços deixa a separação do deployer passar.** Os parâmetros são convertidos para checksum, enquanto o provedor Hardhat devolve o endereço da carteira configurada em minúsculas. No ensaio EDR, o mesmo endereço em dois formatos produziu `publicAddressMatch: false` e `sameAdminRejected: false`. No deploy remoto, isso afeta tanto a rejeição de uma conta pública de simulação quanto a separação do deployer dos destinatários. Se `admin` for a própria carteira do deployer, a atribuição à mesma carteira é seguida de renúncia e o deployment pode terminar sem administrador raiz. A checagem posterior chega depois das transações. **Correção sugerida.** Usar igualdade de endereços normalizada nas duas verificações pré-deploy e cobrir os formatos equivalentes na validação local. [deploy-sepolia.ts:15](../../contracts/scripts/deploy-sepolia.ts#L15) · [deployment-parameters.ts:34](../../contracts/scripts/lib/deployment-parameters.ts#L34) · [deployment-parameters.ts:67](../../contracts/scripts/lib/deployment-parameters.ts#L67) · [GlinaNexus.ts:59](../../contracts/ignition/modules/GlinaNexus.ts#L59)

2. **Bloqueia Sepolia — o atestador assina EIP-712 antes da aprovação explícita.** A chamada a `signTypedData` precede o envio. A versão instalada do Hardhat trata `eth_signTypedData_v4` localmente para chaves do keystore, e o gate do projeto pede confirmação apenas para os métodos de envio. A assinatura atesta os dados e sua validade permite que qualquer conta que a receba submeta a mensagem ao oráculo. Se o operador recusar `ENVIAR`, o script segura a transmissão, mas a assinatura já foi calculada. Aprovar só o envio seria aceitável com autorização prévia e explícita para que um atestador dedicado assine automaticamente nesse escopo. O roteiro atual descreve aprovação do atestador e não explicita essa autorização. **Correção sugerida.** Pedir confirmação distinta antes de assinar em Sepolia, mostrando atestador, chain, oráculo, token, reserva, marca de resgate, sequência, horários, efeito esperado na cobertura e digest EIP-712. Manter a aprovação por envio e exibir os dados semânticos da etapa junto ao resumo da transação. [demo-market.ts:195](../../contracts/scripts/demo-market.ts#L195) · [network-gate.ts:13](../../contracts/scripts/lib/network-gate.ts#L13) · [network-gate.ts:64](../../contracts/scripts/lib/network-gate.ts#L64) · [ReserveOracle.sol:204](../../contracts/src/ReserveOracle.sol#L204) · [integracao-servicos.md:31](../integracao-servicos.md#L31)

3. **Corrigir antes da entrega — o ensaio muda o estado compartilhado mesmo com partes dedicadas.** A carteira da tesouraria usa o registro global. Uma credencial válida de outro grupo pode ser substituída pelo primeiro grupo comum a BRL e ao ativo, alterando a elegibilidade da tesouraria para outros tokens. As atestações sobrescrevem a reserva por token e o déficit suspende a emissão de todo o ativo. Também é possível emitir credenciais e registrar lastro antes que um teto de saldo incompatível interrompa a demonstração. **Correção sugerida.** Exigir confirmação do deployment dedicado a dados fictícios e validar, antes dos envios, credencial atual da tesouraria, limites, saldo dos participantes, estado de lastro e impacto sobre a oferta existente. Se houver estado fora da configuração prevista, abortar com diagnóstico antes da primeira escrita. [demo-market.ts:79](../../contracts/scripts/demo-market.ts#L79) · [demo-market.ts:103](../../contracts/scripts/demo-market.ts#L103) · [demo-market.ts:163](../../contracts/scripts/demo-market.ts#L163) · [IdentityRegistry.sol:41](../../contracts/src/IdentityRegistry.sol#L41) · [ReserveOracle.sol:221](../../contracts/src/ReserveOracle.sol#L221)

4. **Corrigir antes da entrega — a evidência da demo pode ser sobrescrita em concorrência e a recuperação do déficit é manual.** A verificação de existência antecede a conexão, a checagem e as transações, sem reserva exclusiva do destino. Duas sessões podem passar a checagem antes da primeira gravação e depois substituir o mesmo JSON com `rename`. Se a execução parar após o déficit, o arquivo parcial bloqueia nova execução e arquivá-lo reinicia todo o fluxo. Se parar entre o envio e o recibo, o hash aparece no terminal antes de entrar no arquivo. **Correção sugerida.** Reservar o destino com trava exclusiva antes da primeira operação, registrar hashes pendentes ao receber o retorno do envio e permitir retomada explícita de uma execução conferida, incluindo uma etapa isolada de restauração. Tratar apenas `ENOENT` como inexistência. O smoke já demonstra a trava exclusiva. [demo-market.ts:31](../../contracts/scripts/demo-market.ts#L31) · [demo-market.ts:163](../../contracts/scripts/demo-market.ts#L163) · [demo-market.ts:231](../../contracts/scripts/demo-market.ts#L231) · [smoke-sepolia.ts:18](../../contracts/scripts/smoke-sepolia.ts#L18)

5. **Corrigir antes da entrega — a validação do manifesto cobre endereços e membros conhecidos.** O bytecode do registro e das quatro moedas é comparado ao artefato. Para cota, oráculo e mercado, o check usa as leituras de configuração e o manifesto apenas grava o hash do código encontrado. Além disso, um administrador pode atribuir um papel a uma carteira fora do conjunto examinado, ou o mercado pode ganhar outra moeda elegível após o deploy, sem reprovar as checagens atuais. O consumidor web rejeita endereços repetidos e o gerador não faz essa validação explicitamente. **Correção sugerida.** Conferir oito endereços distintos antes da gravação, validar os runtimes esperados com as referências imutáveis aplicáveis e usar o journal e os eventos de papéis e listagem para confrontar o conjunto efetivo quando o objetivo for atestar o deployment completo. [check-deployment.ts:22](../../contracts/scripts/lib/check-deployment.ts#L22) · [check-deployment.ts:57](../../contracts/scripts/lib/check-deployment.ts#L57) · [manifest.ts:25](../../contracts/scripts/manifest.ts#L25) · [deployment-config.ts:29](../../apps/web/src/deployment-config.ts#L29) · [SecondaryMarket.sol:255](../../contracts/src/SecondaryMarket.sol#L255)

6. **Corrigir antes da entrega — a proveniência pode apontar para Git limpo e para um bloco que não reúne as leituras.** O `git status` de `source.dirty` só cobre `src` e `ignition` relativos ao diretório de execução. Na cópia temporária, o Git mostrou `M contracts/hardhat.config.ts` e o manifesto publicou `dirty: false`. Alterações no próprio verificador também ficam fora do recorte. Além disso, `checkedAtBlock` é obtido após as leituras a `latest`; em Sepolia, uma atualização numa política ou listagem durante a coleta pode fazer a evidência combinar estados de blocos diferentes. **Correção sugerida.** Resolver a raiz do Git e validar o estado dos arquivos versionados relevantes, incluindo scripts, config e lockfile, ou registrar explicitamente o recorte. Fixar um bloco no início e usar seu número nas leituras de verificação e bytecode. [manifest.ts:19](../../contracts/scripts/manifest.ts#L19) · [manifest.ts:34](../../contracts/scripts/manifest.ts#L34) · [manifest.ts:57](../../contracts/scripts/manifest.ts#L57)

7. **Corrigir antes da entrega — o recibo prova os saldos das três pernas, com cobertura parcial dos eventos e da oferta.** O aceite compara as sete posições de saldo e a quantidade de eventos `Settled`. Um evento com comprador, tarifa ou identificador incorreto, acompanhado de saldos corretos, passa pelo script. O JSON do déficit preserva `reason=15` e o recibo revertido, mas nem os valores de oferta total comparados nem o resultado de `canIssue` após a restauração são gravados. **Correção sugerida.** Validar e registrar emissor e argumentos do `Settled`, as transferências esperadas e o estado final da oferta e da proposta. Persistir oferta total antes/depois da tentativa e o resultado de `canIssue` após a restauração. [demo-market.ts:128](../../contracts/scripts/demo-market.ts#L128) · [demo-market.ts:146](../../contracts/scripts/demo-market.ts#L146) · [demo-market.ts:163](../../contracts/scripts/demo-market.ts#L163) · [SecondaryMarket.sol:389](../../contracts/src/SecondaryMarket.sol#L389)

8. **Observação — identificadores únicos no T1, com cinco IDs alterados em relação à base.** A inspeção do módulo mostrou 83 futuros e 83 IDs únicos, com `GlinaNexus#BRL`, `#EUR`, `#USD` e `#GBP` distintos. As duas chamadas de reserva para cada uma de BRL e EUR ganharam underscores em lugar dos pontos do ID automático da base. A listagem EUR mudou de `GlinaNexus#SecondaryMarket.setAssetListed` para `GlinaNexus#market_list_EUR`. O procedimento documentado de repetir com o mesmo commit segue coerente. Se houver journal criado no commit-base, os cinco futuros não mantêm a identidade original. **Correção sugerida.** Documentar a mudança para journals de outro commit ou preservar os IDs anteriores dessas chamadas quando houver requisito de continuidade. [GlinaNexus.ts:27](../../contracts/ignition/modules/GlinaNexus.ts#L27) · [GlinaNexus.ts:35](../../contracts/ignition/modules/GlinaNexus.ts#L35) · [integracao-servicos.md:71](../integracao-servicos.md#L71)

9. **Observação — os números e o roteiro têm ressalvas de operação.** As 15 transações são do cenário inicial sem credenciais ou saldos. O script pode pular credenciais e pares de atestação/emissão quando o saldo já cobre a operação. Nesta execução a faixa das atestações EUR foi 67.470 a 99.003 gas, contra 67.470 a 98.979 no relatório. A diferença observada para o total da base foi de 24 gas e o total T1 coincidiu. A CI exercita apenas EUR no fluxo de mercado e lastro, embora confira as quatro moedas no deploy. O relatório agrupa o manifesto com a aprovação por transação, enquanto o manifesto remoto faz leituras. O roteiro já usa registrador e emissor no smoke, mas no trecho da demo só repete o abastecimento de vendedor, comprador e atestador. **Correção sugerida.** Especificar os 15 envios para o estado inicial, tratar gas observado como amostra, registrar os cinco signatários que precisam de saldo para a demo e a confirmação de leitura do manifesto. Incluir USD e GBP na CI caso se queira a mesma cobertura ponta a ponta em todos os ativos. [demo-market.ts:88](../../contracts/scripts/demo-market.ts#L88) · [demo-market.ts:103](../../contracts/scripts/demo-market.ts#L103) · [ci.yml:48](../../.github/workflows/ci.yml#L48) · [integracao-servicos.md:71](../integracao-servicos.md#L71) · [t1-sepolia-readiness.md:24](../reports/t1-sepolia-readiness.md#L24)

## Ambiente e limites

- PowerShell, Node v24.18.0, npm/npx 11.16.0 e solc 0.8.28. Usei cópias temporárias dos arquivos do checkout sob `$env:TEMP\codex-review-t1`, com os comandos de contratos executados em `contracts/` dessas cópias. Isso isolou artefatos, cache e arquivos transitórios. A varredura de segredos rodou na raiz original. O npm ficou em modo offline, com cache temporário, e um preload local bloqueou TCP em Node. Usei o cache de solc já disponível. O Python e o JDK ficaram fora do escopo dos comandos solicitados.
- A web da T1 não tinha `node_modules`. Usei os pacotes locais já instalados na T2, cujo `package-lock.json` tem o mesmo hash da T1, com junções por pacote para deixar o cache do Vite na pasta temporária. Copiei o fixture versionado `economics/twin/out/default/resumo.csv`. As tentativas anteriores falharam com `EPERM` ao escrever pelo link para a pasta inteira e `ENOENT` na cópia sem o CSV. O preload inicialmente exigiu normalizar os separadores Windows para barras. Para Git, usei configuração apenas no processo para a propriedade da cópia e um arquivo de exclusão vazio no TEMP, pois o ignore global era inacessível. A primeira geração do manifesto exibiu o erro de Git com `NUL` e entrou no fallback conservador. A repetição registrou o commit correto e `dirty: false` no recorte limpo.
- A aprovação TTY real, a resolução de chaves no keystore, o comportamento do RPC, as confirmações remotas, a publicação do manifesto web e a execução da CI hospedada ficaram sem teste por escopo. A análise desses caminhos é estática. O orçamento usa gas da EDR e uma taxa hipotética de 20 gwei. Nenhum comando usou rede, RPC externo, chaves do operador ou a confirmação Sepolia. A entrega consiste neste arquivo não rastreado, com os arquivos versionados preservados.

## Saídas capturadas

As seções abaixo reproduzem stdout e stderr dos comandos. O código de saída 1 de `--web` é intencional. As medições auxiliares vieram de consultas à EDR e de validação em memória, sem publicação web.

### `npm run build` (contracts, saída 0)

```text

> build
> hardhat build


Compiled 18 Solidity files with solc 0.8.28 (evm target: cancun)
```

### `node scripts/check-deploy.ts` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
```

### `node scripts/demo-market.ts` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Envio | etapa=credencial-vendedor tx=0x2405e3f9…
Recibo | etapa=credencial-vendedor status=success bloco=84 gas=53589
Envio | etapa=credencial-comprador tx=0x57d6e7bd…
Recibo | etapa=credencial-comprador status=success bloco=85 gas=53589
Envio | etapa=credencial-tesouraria tx=0xfd0fdcbb…
Recibo | etapa=credencial-tesouraria status=success bloco=86 gas=53589
Envio | etapa=atestacao-BRL tx=0x19285398…
Recibo | etapa=atestacao-BRL status=success bloco=87 gas=99003
Envio | etapa=emissao-BRL tx=0xd45a5766…
Recibo | etapa=emissao-BRL status=success bloco=88 gas=112071
Envio | etapa=atestacao-EUR tx=0x9aa3ba1f…
Recibo | etapa=atestacao-EUR status=success bloco=89 gas=99003
Envio | etapa=emissao-EUR tx=0xc3bbb879…
Recibo | etapa=emissao-EUR status=success bloco=90 gas=112071
Envio | etapa=aprovacao-ativo tx=0xa567f0c2…
Recibo | etapa=aprovacao-ativo status=success bloco=91 gas=79650
Envio | etapa=oferta tx=0xb978f2f2…
Recibo | etapa=oferta status=success bloco=92 gas=129279
Envio | etapa=aprovacao-brl tx=0xd1ecd893…
Recibo | etapa=aprovacao-brl status=success bloco=93 gas=79650
Envio | etapa=proposta tx=0xc1a25b9a…
Recibo | etapa=proposta status=success bloco=94 gas=230582
Envio | etapa=aceite tx=0xe6883844…
Recibo | etapa=aceite status=success bloco=95 gas=294616
Envio | etapa=deficit-EUR tx=0x74e4e5c1…
Recibo | etapa=deficit-EUR status=success bloco=96 gas=67603
Envio | etapa=emissao-bloqueada-EUR tx=0xf0ef94db…
Recibo | etapa=emissao-bloqueada-EUR status=reverted bloco=97 gas=65742
Envio | etapa=restauracao-EUR tx=0xf6ae99b0…
Recibo | etapa=restauracao-EUR status=success bloco=98 gas=67470
Evidências | deployments/local-demo-mercado.json
Demonstração OK | EUR | bruto=58500 tarifa=585 | déficit bloqueou a emissão e a restauração a liberou.
```

### `node scripts/demo-market.ts --asset=USD` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Envio | etapa=credencial-vendedor tx=0x9fcf5cbf…
Recibo | etapa=credencial-vendedor status=success bloco=84 gas=53589
Envio | etapa=credencial-comprador tx=0x6a6f185e…
Recibo | etapa=credencial-comprador status=success bloco=85 gas=53589
Envio | etapa=credencial-tesouraria tx=0xfe58ddd3…
Recibo | etapa=credencial-tesouraria status=success bloco=86 gas=53589
Envio | etapa=atestacao-BRL tx=0x2c238a98…
Recibo | etapa=atestacao-BRL status=success bloco=87 gas=99003
Envio | etapa=emissao-BRL tx=0xd45a5766…
Recibo | etapa=emissao-BRL status=success bloco=88 gas=112071
Envio | etapa=atestacao-USD tx=0xa5d43138…
Recibo | etapa=atestacao-USD status=success bloco=89 gas=98991
Envio | etapa=emissao-USD tx=0xd0d6daf4…
Recibo | etapa=emissao-USD status=success bloco=90 gas=112071
Envio | etapa=aprovacao-ativo tx=0xffc397fa…
Recibo | etapa=aprovacao-ativo status=success bloco=91 gas=79650
Envio | etapa=oferta tx=0xa434bc74…
Recibo | etapa=oferta status=success bloco=92 gas=129279
Envio | etapa=aprovacao-brl tx=0xd1ecd893…
Recibo | etapa=aprovacao-brl status=success bloco=93 gas=79650
Envio | etapa=proposta tx=0xddfa6232…
Recibo | etapa=proposta status=success bloco=94 gas=230582
Envio | etapa=aceite tx=0x4027d3c2…
Recibo | etapa=aceite status=success bloco=95 gas=294616
Envio | etapa=deficit-USD tx=0x9d131307…
Recibo | etapa=deficit-USD status=success bloco=96 gas=67603
Envio | etapa=emissao-bloqueada-USD tx=0x8f1e66d6…
Recibo | etapa=emissao-bloqueada-USD status=reverted bloco=97 gas=65742
Envio | etapa=restauracao-USD tx=0x90fbde6b…
Recibo | etapa=restauracao-USD status=success bloco=98 gas=67470
Evidências | deployments/local-demo-mercado.json
Demonstração OK | USD | bruto=58500 tarifa=585 | déficit bloqueou a emissão e a restauração a liberou.
```

### `node scripts/demo-market.ts --asset=GBP` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Envio | etapa=credencial-vendedor tx=0xb9505b62…
Recibo | etapa=credencial-vendedor status=success bloco=84 gas=53589
Envio | etapa=credencial-comprador tx=0xec2aed2c…
Recibo | etapa=credencial-comprador status=success bloco=85 gas=53589
Envio | etapa=credencial-tesouraria tx=0x13ee30c2…
Recibo | etapa=credencial-tesouraria status=success bloco=86 gas=53589
Envio | etapa=atestacao-BRL tx=0xa38aeff9…
Recibo | etapa=atestacao-BRL status=success bloco=87 gas=98991
Envio | etapa=emissao-BRL tx=0xd45a5766…
Recibo | etapa=emissao-BRL status=success bloco=88 gas=112071
Envio | etapa=atestacao-GBP tx=0x9fbac6e3…
Recibo | etapa=atestacao-GBP status=success bloco=89 gas=98991
Envio | etapa=emissao-GBP tx=0x2fa92cff…
Recibo | etapa=emissao-GBP status=success bloco=90 gas=112071
Envio | etapa=aprovacao-ativo tx=0xcbbea78d…
Recibo | etapa=aprovacao-ativo status=success bloco=91 gas=79650
Envio | etapa=oferta tx=0xf796d4c8…
Recibo | etapa=oferta status=success bloco=92 gas=129267
Envio | etapa=aprovacao-brl tx=0xd1ecd893…
Recibo | etapa=aprovacao-brl status=success bloco=93 gas=79650
Envio | etapa=proposta tx=0xff634438…
Recibo | etapa=proposta status=success bloco=94 gas=230582
Envio | etapa=aceite tx=0x86cf6d7a…
Recibo | etapa=aceite status=success bloco=95 gas=294616
Envio | etapa=deficit-GBP tx=0xabf76cf5…
Recibo | etapa=deficit-GBP status=success bloco=96 gas=67591
Envio | etapa=emissao-bloqueada-GBP tx=0xf92f41a2…
Recibo | etapa=emissao-bloqueada-GBP status=reverted bloco=97 gas=65742
Envio | etapa=restauracao-GBP tx=0xc404ab63…
Recibo | etapa=restauracao-GBP status=success bloco=98 gas=67458
Evidências | deployments/local-demo-mercado.json
Demonstração OK | GBP | bruto=58500 tarifa=585 | déficit bloqueou a emissão e a restauração a liberou.
```

### `node scripts/manifest.ts` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Manifesto | deployments/local-manifest.json | 8 contratos conferidos
```

### `node scripts/manifest.ts --web` (contracts, saída 1)

```text
file:///C:/Users/Joao%20Victor/AppData/Local/Temp/codex-review-t1/run-20261128-221945/snapshot/contracts/scripts/manifest.ts:17
if (web && !remote) throw new Error("--web só vale para o deployment Sepolia conferido (--confirm-sepolia).");
                          ^

Error: --web só vale para o deployment Sepolia conferido (--confirm-sepolia).
    at file:///C:/Users/Joao%20Victor/AppData/Local/Temp/codex-review-t1/run-20261128-221945/snapshot/contracts/scripts/manifest.ts:17:27

Node.js v24.18.0
```

### `node scripts/smoke-sepolia.ts` (contracts, saída 0)

```text
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Credencial fictícia | carteira=0xa0Ee7A142d267C1f36714E4a8F75612F20a79720 grupo=1 expira=1795990982
Envio | etapa=Credencial tx=0x14bae042…
Recibo | etapa=Credencial status=success bloco=84 gas=53589
Credencial fictícia | carteira=0xBcd4042DE499D14e55001CcbB24a551F3b954096 grupo=1 expira=1795990982
Envio | etapa=Credencial tx=0x7802d1f7…
Recibo | etapa=Credencial status=success bloco=85 gas=53577
Emissão fictícia | carteira=0xa0Ee7A142d267C1f36714E4a8F75612F20a79720 cotas=10
Envio | etapa=Emissão tx=0x3516ce7f…
Recibo | etapa=Emissão status=success bloco=86 gas=93363
canTransfer | etapa=success permitido=true reason=0
Envio | etapa=success tx=0xda44ee74…
Recibo | etapa=success status=success bloco=87 gas=81496
canTransfer | etapa=failure permitido=false reason=3
Envio | etapa=failure tx=0xca5fdfa4…
Recibo | etapa=failure status=reverted bloco=88 gas=43498
Evidências | deployments/local-evidencias.json
```

### `npx hardhat test solidity` (contracts, saída 0)

```text
No contracts to compile

Running Solidity tests

  test/Gas.t.sol:GasSettlementEmptyTest
R08 market.threeTransferFrom.empty 185740
R08 market.threeTransferFrom.empty.oz 107379
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.empty 295358
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasOrdersTest
R08 market.submitProposal.next 195402
    ✔ test_Gas_SubmitNextProposal()
R08 market.submitProposal.first 212502
    ✔ test_Gas_SubmitFirstProposal()
R08 market.postOffer.next 96018
    ✔ test_Gas_PostNextOffer()
R08 market.postOffer.first 113118
    ✔ test_Gas_PostFirstOffer()

  test/Gas.t.sol:GasShareTest
R08 share.transfer.funded 45775
R08 share.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 share.transferFrom.funded 60321
R08 share.transferFrom.funded.oz 21502
    ✔ test_Gas_TransferFromFunded()
R08 share.transferFrom.empty 77421
R08 share.transferFrom.empty.oz 38602
    ✔ test_Gas_TransferFromEmpty()
R08 share.transfer.empty 62875
R08 share.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 share.setPolicy.update 28113
    ✔ test_Gas_SetPolicy()
R08 share.redeem.partial 25246
R08 share.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 share.redeem.full 25246
R08 share.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 share.issue.funded 48191
R08 share.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 share.issue.empty 102451
R08 share.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 share.canTransfer.funded 37506
    ✔ test_Gas_CanTransferFunded()
R08 share.canTransferFrom.funded 48735
    ✔ test_Gas_CanTransferFromFunded()
R08 share.canTransferFrom.empty 48735
    ✔ test_Gas_CanTransferFromEmpty()
R08 share.canTransfer.empty 37506
    ✔ test_Gas_CanTransferEmpty()
R08 share.canIssue.funded 26055
    ✔ test_Gas_CanIssueFunded()
R08 share.canIssue.empty 26055
    ✔ test_Gas_CanIssueEmpty()

  test/Gas.t.sol:GasSettlementFundedTest
R08 market.threeTransferFrom.funded 134440
R08 market.threeTransferFrom.funded.oz 56079
    ✔ test_Gas_ThreeTransferFrom()
R08 market.acceptProposal.funded 244058
    ✔ test_Gas_AcceptProposal()

  test/Gas.t.sol:GasRegistryOracleTest
R08 identity.revoke.present 36629
    ✔ test_Gas_RevokeCredential()
R08 identity.revoke.absent 33829
    ✔ test_Gas_RevokeAbsentCredential()
R08 identity.issue.renew 15402
    ✔ test_Gas_RenewCredential()
R08 oracle.submit.renew 44081
    ✔ test_Gas_RenewAttestation()
R08 identity.issue.new 34717
    ✔ test_Gas_IssueNewCredential()
R08 oracle.submit.first 78281
    ✔ test_Gas_FirstAttestation()

  test/Gas.t.sol:GasCurrencyTest
R08 currency.transfer.funded 45774
R08 currency.transfer.funded.oz 15842
    ✔ test_Gas_TransferFunded()
R08 currency.transferFrom.funded 60358
R08 currency.transferFrom.funded.oz 21503
    ✔ test_Gas_TransferFromFunded()
R08 currency.transferFrom.empty 77458
R08 currency.transferFrom.empty.oz 38603
    ✔ test_Gas_TransferFromEmpty()
R08 currency.transfer.empty 62874
R08 currency.transfer.empty.oz 32942
    ✔ test_Gas_TransferEmpty()
R08 currency.setPolicy.update 28142
    ✔ test_Gas_SetPolicy()
R08 currency.redeem.partial 47451
R08 currency.redeem.partial.oz 15556
    ✔ test_Gas_RedeemPartial()
R08 currency.redeem.full 47451
R08 currency.redeem.full.oz 15556
    ✔ test_Gas_RedeemFull()
R08 currency.issue.funded 66887
R08 currency.issue.funded.oz 15453
    ✔ test_Gas_IssueFunded()
R08 currency.issue.empty 121147
R08 currency.issue.empty.oz 32553
    ✔ test_Gas_IssueEmpty()
R08 currency.canTransfer.funded 37546
    ✔ test_Gas_CanTransferFunded()
R08 currency.canTransferFrom.funded 48828
    ✔ test_Gas_CanTransferFromFunded()
R08 currency.canTransferFrom.empty 48828
    ✔ test_Gas_CanTransferFromEmpty()
R08 currency.canTransfer.empty 37546
    ✔ test_Gas_CanTransferEmpty()
R08 currency.canIssue.funded 44471
    ✔ test_Gas_CanIssueFunded()
R08 currency.canIssue.empty 44471
    ✔ test_Gas_CanIssueEmpty()

  test/Policies.t.sol:PoliciesTest
    ✔ test_ValidTransfer_AfterLockup()
    ✔ test_TransferFrom_LockupCapPauseExpiryAllowance()
    ✔ test_TransferFrom_EnforcesSameGuards()
    ✔ test_SupplyLimit_NoPanic()
    ✔ test_SeparatedRoles()
    ✔ test_RevertWhen_ZeroIssue_LockUnchanged()
    ✔ test_RevertWhen_SenderRevoked_BalanceKept()
    ✔ test_RevertWhen_RecipientNotApproved()
    ✔ test_RevertWhen_RecipientGroupNotAllowed()
    ✔ test_RevertWhen_Paused()
    ✔ test_RevertWhen_NonRoleCallsAdminFunctions()
    ✔ test_RevertWhen_NonRegistrarIssuesCredential()
    ✔ test_RevertWhen_NonIssuerIssues()
    ✔ test_RevertWhen_NonAdminSetsPolicy()
    ✔ test_RevertWhen_LockupActive()
    ✔ test_RevertWhen_IssueToUnapproved()
    ✔ test_RevertWhen_IssueToGroupNotAllowed()
    ✔ test_RevertWhen_InvalidPolicy()
    ✔ test_RevertWhen_CredentialExpiryInvalid()
    ✔ test_RevertWhen_CredentialExpired()
    ✔ test_RevertWhen_ConcentrationExceeded_Transfer()
    ✔ test_RevertWhen_ConcentrationExceeded_Issue()
    ✔ test_RedeemRevokedHolder_ClampsLock()
    ✔ test_PolicyVersionIncrements()
    ✔ test_LoweringCap_BlocksEntryOnly()
    ✔ test_Lockup_SecondaryReceiptIsFree()
    ✔ test_Lockup_NewIssueExtendsWholeLock()
    ✔ test_Jurisdiction_GestorWidensPolicy()
    ✔ test_InvalidAddressReason()
    ✔ test_Events()
    ✔ test_Currency_AcceptsBothGroups()
    ✔ test_CapComparison_ExactAndAbove()
    ✔ test_CanTransferFrom_AllowanceExactAndInfinite()
    ✔ testFuzz_RedeemWhilePausedRequiresRoleAndBalance(uint256,uint256) (runs: 1000)

  test/Fix1.t.sol:Fix1Test
    ✔ test_SubmitRejectsTreasuryChangedSinceQuote()
    ✔ test_SubmitRejectsStaleVersionForEitherToken()
    ✔ test_SameVersionDifferentContentChangesTermsAndRejectsStaleQuote()
    ✔ test_RecredentialInvalidatesOwnerAndSpenderAllowances()
    ✔ test_MarketRequiresExclusionAndZeroInitialBalances()
    ✔ test_MarketCannotBeCredentialedOrReceiveProjectTokens()
    ✔ test_ExcludedMarketRetainsAllowanceAndAdminHandover()
    ✔ testFuzz_FirstExclusionInvalidatesOperatorAllowance(uint256,uint256) (runs: 1000)

  test/Fuzz.t.sol:FuzzTest
    ✔ testFuzz_CanTransferMatchesExecution(uint8,uint8,uint256,uint32) (runs: 1000)
    ✔ testFuzz_CanTransferFromMatchesExecution(uint8,uint8,uint256,uint256,uint32) (runs: 1000)

  test/MarketInvariant.t.sol:MarketInvariantTest
Bound result 10000
Bound result 585
Bound result 1
Bound result 0
Bound result 1
Bound result 1
Bound result 1
    ✔ test_HandlerSettlesAndBlocksReplay()
    ✔ invariant_SettlementDeltasMatchModel() (runs: 64)
    ✔ invariant_NoDoubleSettlement() (runs: 64)
    ✔ invariant_MarketHoldsNothing() (runs: 64)
    ✔ invariant_ExecutedMatchesModel() (runs: 64)
    ✔ invariant_Conservation() (runs: 64)

  test/Market.t.sol:MarketTest
    ✔ test_UnknownIds()
    ✔ test_SpecExample_HappyPath()
    ✔ test_SelfTradeRejected()
    ✔ test_Replay_DoubleAcceptReverts()
    ✔ test_Reentrancy_Blocked()
    ✔ test_ProposalAboveAsk_SellerPicksBest()
    ✔ test_PriceBelowAskRejected()
    ✔ test_PolicyVersionChanged_BlocksPendingProposal()
    ✔ test_OnlySellerAccepts()
    ✔ test_OfferPostedEventCarriesHash()
    ✔ test_MarketCannotBeFeeRecipient()
    ✔ test_Listing_RejectsNonCurrency()
    ✔ test_Ineligible_TokenPausedAndBuyerLockup()
    ✔ test_Ineligible_SellerWrongGroupForBrl()
    ✔ test_Ineligible_SellerRevokedAfterPosting()
    ✔ test_Ineligible_FeeRecipientNotApproved()
    ✔ test_Ineligible_BuyerWrongGroupForAsset()
    ✔ test_Ineligible_BuyerWithoutCredential()
    ✔ test_HashDomain_ChainAndInstance()
    ✔ test_Fee_ZeroSkipsFeeLeg()
    ✔ test_Fee_UpperBoundAndRole()
    ✔ test_Fee_RoundingRaisesEffectiveRateAfterProposal()
    ✔ test_Fee_RaisedAfterProposal_MaxFeeProtects()
    ✔ test_Fee_NominalLimitWithOneCentGross()
    ✔ test_Fee_ExactGross_MaxBps()
    ✔ test_Fee_AndGross_RoundUp()
    ✔ test_FeeRecipientIsPartyRejected()
    ✔ test_FeeRecipientFrozenAtProposal()
    ✔ test_Expiry_ProposalBoundary()
    ✔ test_Expiry_OfferBoundary()
    ✔ test_Expiry_InvalidValues()
    ✔ test_Events()
    ✔ test_ChangedTerms_Rejected()
    ✔ test_CancelWorksWhilePaused()
    ✔ test_CancelRequiresMatchingHash()
    ✔ test_CancelProposal()
    ✔ test_CancelOffer()
    ✔ test_CancelAfterExecution_Reverts()
    ✔ test_Atomic_ThirdLegFailsInToken_FirstLegsRolledBack()
    ✔ test_Atomic_SellerLacksCurrencyOrAllowance()
    ✔ test_Atomic_LyingTokenRejected()
    ✔ test_Atomic_BuyerLacksBrlForPayment()
    ✔ test_Atomic_BuyerLacksBrlForFeeOnly()
    ✔ test_Atomic_BuyerAllowanceShort()
    ✔ test_AmountTooLarge()
    ✔ test_Admission_LyingTokenRejectedOnBothSides()
    ✔ test_Admin_ListingPauseAndInputs()
    ✔ testFuzz_SettlementConservesBothTokens(uint128,uint128,uint16) (runs: 1000)
    ✔ testFuzz_SettledOfferNeverSettlesAgain(uint8,bytes32,uint8,uint32) (runs: 1000)
    ✔ testFuzz_PreviewMatchesExecution(uint256,uint256,uint256,uint8,uint256) (runs: 1000)
    ✔ testFuzz_FeeLimits(uint16,uint128) (runs: 1000)
    ✔ testFuzz_CancelWorksWhilePaused(uint64) (runs: 1000)

  test/Reserve.t.sol:ReserveFuzzTest
    ✔ testFuzz_IssuanceRespectsCoverage(uint256,uint256,uint256,uint256,uint256,uint256,uint32) (runs: 1000)

  test/SettlementRollback.t.sol:SettlementRollbackTest
    ✔ testFuzz_RollbackAfterPaymentTokenFailure(uint128,uint128,bool) (runs: 1000)

  test/Reserve.t.sol:ReserveTest
    ✔ test_ZeroReserveAccepted()
    ✔ test_SpecExample_Issue5000Passes_5000_01Fails()
    ✔ test_RevokeAttestation_BlocksIssuance_OldStaysInvalid()
    ✔ test_RevertWhen_WrongToken()
    ✔ test_RevertWhen_WrongSigner_Or_RevokedAttestor()
    ✔ test_RevertWhen_WrongChainOrVerifyingContract()
    ✔ test_RevertWhen_ValidityTooLong()
    ✔ test_RevertWhen_TokenNotContract()
    ✔ test_RevertWhen_TamperedReserve()
    ✔ test_RevertWhen_SequenceGapTooLarge()
    ✔ test_RevertWhen_ReplayedAttestation()
    ✔ test_RevertWhen_OldSequenceAfterNewer()
    ✔ test_RevertWhen_NonRoleChangesReserveGovernance()
    ✔ test_RevertWhen_MalformedOrMalleableSignature()
    ✔ test_RevertWhen_IssuedAtGoesBackwards()
    ✔ test_RevertWhen_FutureRedeemedMark_EvenAfterCounterCatchesUp()
    ✔ test_RevertWhen_FutureMarkWithMaxReserve()
    ✔ test_RevertWhen_FutureIssuedAt()
    ✔ test_RevertWhen_AnySignedFieldMutated()
    ✔ test_RevertWhen_AlreadyExpired()
    ✔ test_RedemptionAfterSnapshot_DeductedFromReserve()
    ✔ test_RaisingK_EntersRestrictedMode_TransfersContinue()
    ✔ test_NotConfigured_And_NoAttestation()
    ✔ test_MinCoverage_BoundsAndRounding()
    ✔ test_ExpiredAttestationBlocksIssuance_NoIntermediateTx()
    ✔ test_Events()
    ✔ test_DigestMatchesIndependentEip712()
    ✔ test_Deficit_ReturnToNormalOnlyWithSufficientValidAttestation()
    ✔ test_Deficit_RecordedAndBlocksIssuance_TransfersAndRedeemWork()
    ✔ test_CoverageMath_512BitBoundaries()
    ✔ test_ConcurrentIssuance_SameBlock_SecondFails()
    ✔ testFuzz_RevertWhen_AttestationBoundsExceeded(uint64,uint64,uint256) (runs: 1000)

  test/Invariant.t.sol:InvariantTest
    ✔ invariant_SupplyMatchesNetIssuance() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoGuardBypass() (runs: 64)
    ✔ invariant_LockMatchesModel() (runs: 64)
    ✔ invariant_Conservation() (runs: 64)
    ✔ invariant_Concentration() (runs: 64)
    ✔ invariant_ActiveRawLockFitsBalance() (runs: 64)

  test/Reserve.t.sol:ReserveInvariantTest
    ✔ test_HandlerReachesAllOutcomes()
    ✔ invariant_SupplyMatchesModel() (runs: 64)
    ✔ invariant_OracleAndTokenAgree() (runs: 64)
    ✔ invariant_NoWrongRejection() (runs: 64)
    ✔ invariant_NoUncoveredIssuance() (runs: 64)
    ✔ invariant_MultiWalletConservation() (runs: 64)
    ✔ invariant_IssuanceAlwaysCovered() (runs: 64)


  194 passing
```

### `node scripts/check-secrets.mjs` (raiz, saída 0)

```text
Varredura local: 308 arquivos de texto, 0 linhas suspeitas.
```

### `npx vitest run` (apps/web, saída 0)

```text

 RUN  v5.1.2 C:/Users/Joao Victor/AppData/Local/Temp/codex-review-t1/run-20261128-221945/web-test/apps/web


 Test Files  6 passed (6)
      Tests  56 passed (56)
   Start at  19:23:12
   Duration  5.65s (environment 54%, import 19%, setup 15%, tests 10%, transform 2%)
```

### `node scripts/check-public-config.mjs` (apps/web, saída 0)

```text
Configuração pública validada.
```

### `node review-probe.mts` (contracts, ensaio auxiliar, saída 0)

```text
Deploy EDR {"chainId":31337,"transactions":83,"success":83,"gas":"21085590"}
Comparação local de endereços {"identicalWallet":true,"sameString":false,"publicAddressMatch":false,"publicNormalizedAddressMatch":true,"sameAdminRejected":false}
Validador web local {"empty":{"addresses":{},"errors":[],"isDemo":true},"formatWithEightAddresses":{"addresses":{"USD":"0x0165878a594ca255338adfa4d48449f69242eb8f"},"errors":[],"isDemo":false},"duplicate":{"addresses":{},"errors":["deployment-t1.json"],"isDemo":true},"chain31337":{"addresses":{},"errors":["deployment-t1.json"],"isDemo":true}}
```

### `npm run build` (contracts da base em TEMP, saída 0)

```text

> build
> hardhat build


Compiled 18 Solidity files with solc 0.8.28 (evm target: cancun)
```

### `node review-deploy-base.mts` (contracts da base em TEMP, saída 0)

```text
Deploy EDR base {"chainId":31337,"transactions":55,"success":55,"gas":"14976362"}
```

### `node review-ignition-ids.mts` (contracts, ensaio auxiliar, saída 0)

```text
base {"count":55,"unique":55,"ids":["GlinaNexus#ReserveOracle","GlinaNexus#BRL","GlinaNexus#EUR","GlinaNexus#BRL.setReserveOracle","GlinaNexus#EUR.setReserveOracle","GlinaNexus#BRL.setMinCoverage","GlinaNexus#EUR.setMinCoverage","GlinaNexus#SecondaryMarket.setAssetListed"]}
T1 {"count":83,"unique":83,"ids":["GlinaNexus#ReserveOracle","GlinaNexus#BRL","GlinaNexus#EUR","GlinaNexus#USD","GlinaNexus#GBP","GlinaNexus#market_list_EUR","GlinaNexus#market_list_USD","GlinaNexus#market_list_GBP","GlinaNexus#BRL_setReserveOracle","GlinaNexus#BRL_setMinCoverage","GlinaNexus#EUR_setReserveOracle","GlinaNexus#EUR_setMinCoverage","GlinaNexus#USD_setReserveOracle","GlinaNexus#USD_setMinCoverage","GlinaNexus#GBP_setReserveOracle","GlinaNexus#GBP_setMinCoverage"]}
```

### Teste de proveniência com alteração temporária em hardhat.config.ts

Trecho do status Git e saída da execução local. Os outros itens do status eram arquivos fora da cópia parcial.

```text
 M contracts/hardhat.config.ts
Check OK | 8 contratos | raiz presente (EOA), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.
Manifesto | deployments/local-manifest.json | 8 contratos conferidos
source no manifesto: {"commit":"67a7ab91ddc78bd04060794df26322acd56176b9","dirty":false}
```
