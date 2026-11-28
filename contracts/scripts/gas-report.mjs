import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const contracts = fileURLToPath(new URL("../", import.meta.url));
const repo = fileURLToPath(new URL("../../", import.meta.url));
const reports = join(repo, "docs", "reports");
const readJson = (path) => JSON.parse(readFileSync(join(contracts, path), "utf8"));

const hardhat = readJson("node_modules/hardhat/package.json");
const openZeppelin = readJson("node_modules/@openzeppelin/contracts/package.json");
const hardhatCli = "node_modules/hardhat/" + hardhat.bin.hardhat.replace(/^\.\//, "");
const testArgs = ["test", "solidity"];
const command = ["node", hardhatCli, ...testArgs].join(" ");
const commit = execFileSync("git", ["rev-parse", "HEAD"], { cwd: repo, encoding: "utf8" }).trim();

console.log(`$ ${command}`);
const result = spawnSync(process.execPath, [hardhatCli, ...testArgs], {
  cwd: contracts,
  encoding: "utf8",
  env: { ...process.env, HARDHAT_DISABLE_TELEMETRY: "true", NO_COLOR: "1" },
  maxBuffer: 4 * 1024 * 1024,
});
if (result.error) throw result.error;
process.stdout.write(result.stdout);
process.stderr.write(result.stderr);
if (result.status !== 0) {
  throw new Error(`A suíte Solidity falhou (${result.status ?? result.signal})`);
}

const samples = new Map();
for (const [, key, raw] of result.stdout.matchAll(/^R08 (\S+) (\d+)\s*$/gm)) {
  const amount = Number(raw);
  if (samples.has(key) || !Number.isSafeInteger(amount) || amount <= 0) {
    throw new Error(`Amostra duplicada ou inválida: ${key}`);
  }
  samples.set(key, amount);
}
const used = new Set();
function gas(key) {
  if (!samples.has(key)) throw new Error(`Amostra ausente: ${key}`);
  used.add(key);
  return samples.get(key);
}

function compilerFor(artifactPath) {
  const { buildInfoId } = readJson(`artifacts/${artifactPath}.json`);
  const build = readJson(`artifacts/build-info/${buildInfoId}.json`);
  const { optimizer, evmVersion } = build.input.settings;
  return { solc: build.solcLongVersion, optimizer, evmVersion };
}

const compiler = compilerFor("test/Gas.t.sol/GasShareTest");
for (const artifact of [
  "test/Gas.t.sol/GasCurrencyTest",
  "test/Gas.t.sol/GasRegistryOracleTest",
  "test/Gas.t.sol/GasOrdersTest",
  "test/Gas.t.sol/GasSettlementEmptyTest",
  "test/Gas.t.sol/GasSettlementFundedTest",
]) {
  if (JSON.stringify(compilerFor(artifact)) !== JSON.stringify(compiler)) {
    throw new Error(`Configuração de compilação divergente: ${artifact}`);
  }
}

const format = new Intl.NumberFormat("pt-BR");
const percent = new Intl.NumberFormat("pt-BR", {
  style: "percent",
  signDisplay: "always",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const signed = new Intl.NumberFormat("pt-BR", { signDisplay: "always" });

function row(operation, scenario, key, baseline, baselineKey) {
  const measured = gas(key);
  if (baselineKey === undefined) {
    return `| ${operation} | ${scenario} | ${format.format(measured)} | — | — | — |`;
  }
  const reference = gas(baselineKey);
  const delta = measured - reference;
  return `| ${operation} | ${scenario} | ${format.format(measured)} | ${baseline} (${format.format(reference)}) | ${signed.format(delta)} | ${percent.format(delta / reference)} |`;
}

const balances = [["empty", "Destino zerado"], ["funded", "Destino com saldo"]];
const tokenRows = [];
for (const [prefix, token] of [["share", "RestrictedShare"], ["currency", "TokenizedCurrency"]]) {
  for (const [operation, baseline, scenarios] of [
    ["transfer", "transfer", balances],
    ["transferFrom", "transferFrom", balances],
    ["issue", "mint", balances],
    ["redeem", "burn", [["partial", "Parcial"], ["full", "Integral"]]],
    ["setPolicy", null, [["update", "Atualização"]]],
    ["canTransfer", null, balances],
    ["canTransferFrom", null, balances],
    ["canIssue", null, balances],
  ]) {
    for (const [variant, scenario] of scenarios) {
      const key = `${prefix}.${operation}.${variant}`;
      tokenRows.push(row(
        `${token}.${operation}`, scenario, key, baseline, baseline === null ? undefined : `${key}.oz`,
      ));
    }
  }
}

const serviceRows = [
  row("IdentityRegistry.issue", "Nova credencial", "identity.issue.new"),
  row("IdentityRegistry.issue", "Renovação", "identity.issue.renew"),
  row("IdentityRegistry.revoke", "Credencial presente", "identity.revoke.present"),
  row("IdentityRegistry.revoke", "Credencial ausente", "identity.revoke.absent"),
  row("ReserveOracle.submit", "Primeira atestação", "oracle.submit.first"),
  row("ReserveOracle.submit", "Renovação", "oracle.submit.renew"),
  row("SecondaryMarket.postOffer", "Primeira oferta", "market.postOffer.first"),
  row("SecondaryMarket.postOffer", "Contador existente", "market.postOffer.next"),
  row("SecondaryMarket.submitProposal", "Primeira proposta", "market.submitProposal.first"),
  row("SecondaryMarket.submitProposal", "Contador existente", "market.submitProposal.next"),
];
for (const [variant, scenario] of [["empty", "Três destinos zerados"], ["funded", "Três destinos com saldo"]]) {
  const legs = `market.threeTransferFrom.${variant}`;
  const accept = `market.acceptProposal.${variant}`;
  serviceRows.push(
    row("Três transferFrom de moedas com guardas", scenario, legs, "3× transferFrom OZ", `${legs}.oz`),
    row("SecondaryMarket.acceptProposal", scenario, accept, "3× transferFrom OZ", `${legs}.oz`),
  );
}

if (samples.size !== used.size) {
  throw new Error(`Amostras sem tabela: ${[...samples.keys()].filter((key) => !used.has(key)).join(", ")}`);
}
const table = [
  "| Operação | Estado inicial | Gas | Baseline OZ | Diferença (gas) | Diferença (%) |",
  "| --- | --- | ---: | ---: | ---: | ---: |",
];
const issueWithReserve = gas("currency.issue.funded") - gas("share.issue.funded");
const previewWithReserve = gas("currency.canIssue.funded") - gas("share.canIssue.funded");
const redeemWithCounter = gas("currency.redeem.partial") - gas("share.redeem.partial");
const combinedMarket = gas("market.acceptProposal.funded") - gas("market.threeTransferFrom.funded");
const fullSuiteOutput = result.stdout.trimEnd();
const stderr = result.stderr.trimEnd();
const extraOutput = stderr.length === 0 ? "" : `\n\nSaída de erro do comando\n\n\`\`\`text\n${stderr}\n\`\`\``;

const markdown = `# R08 — Eficiência de gas

- Commit base do checkout, obtido por \`git rev-parse HEAD\` em tempo de execução: \`${commit}\`. Os benchmarks são executados sobre os arquivos presentes no checkout.
- Hardhat ${hardhat.version}, OpenZeppelin Contracts ${openZeppelin.version}, Node ${process.version}.
- Solc ${compiler.solc}, otimizador ${compiler.optimizer.enabled ? "ativo" : "inativo"}, \`runs = ${compiler.optimizer.runs}\`, alvo EVM \`${compiler.evmVersion}\`. Configuração lida dos artefatos do benchmark.
- Reprodução em \`contracts/\` com \`npx hardhat test solidity\` e \`npm run gas\`. O script roda a suíte inteira pelo CLI local do Hardhat e requer o compilador no cache. A saída integral dessa execução está abaixo.

## Metodologia

Cada linha usa o delta entre duas leituras de \`gasleft()\` em torno de um \`CALL\` ou \`STATICCALL\`, incluindo o pequeno custo da chamada e da cópia do retorno no teste. Os argumentos, papéis, credenciais, saldos, allowances, assinaturas e hashes das ordens são preparados fora do intervalo. As leituras para verificar os efeitos vêm depois. Cada teste parte do estado preparado em \`setUp\`. Nos pares executados no mesmo teste, os contratos da amostra e do baseline são distintos.

As linhas comparam **gas bruto de execução interna**. Uma transação tem gas intrínseco de 21.000, custo de calldata e regras de reembolso e de piso de calldata do fork ativo. O recibo também usa a entrada de nível superior da EVM, enquanto o teste usa uma chamada interna. Por exemplo, zerar um saldo ou revogar uma credencial pode gerar reembolso no fim da transação, fora de \`gasleft()\`. Assim, os valores abaixo também servem para views chamadas por outro contrato. Uma consulta \`eth_call\` roda sem cobrança on-chain ao usuário.

Saldo zerado ou existente descreve a transição de storage, chamada de “fria” ou “quente” no escopo do R08. A temperatura de acesso da EVM é independente e reinicia por transação. A execução começa sem pré-leituras dos alvos medidos no teste. A segunda perna em BRL reutiliza acessos da primeira durante a mesma chamada de liquidação.

Os dois tokens usam a mesma política nas comparações diretas, com teto 1.000, grupo A e carência de 30 dias. O remetente da transferência tem carência vencida. O destino com saldo da emissão tem trava vigente; o destino zerado começa sem trava. As emissões começam com supply positivo. O resgate usa uma carteira travada e, na moeda, parte de contador de resgates zero. O \`transferFrom\` direto consome allowance finita e deixa saldo de allowance. As views medem o caminho \`Reason.OK\`.

O mercado reutiliza a configuração do cenário R03, com EUR/BRL sem teto e sem carência nova, quantidade 10.000, pagamento 58.500 e tarifa 585, nas unidades mínimas. Cada grupo de três pernas usa dois tokens, os mesmos saldos e allowances exatas. O contrato auxiliar repete o caminho de três \`transferFrom\` com as moedas do projeto e com ERC20 puro, incluindo o aquecimento compartilhado das duas pernas em BRL. O percentual é \`(medido − baseline) / baseline\`. Onde o ERC20 puro carece de operação equivalente, a tabela usa “—”.

## Tokens e views

${[...table, ...tokenRows].join("\n")}

## Registro, oráculo e mercado

${[...table, ...serviceRows].join("\n")}

## De onde vem o custo

- **Transferências e views.** Pausa, até duas consultas ao registro por carteira (verificação/validade e grupo), máscara de grupos, saldo do remetente, leitura da trava e teto do destinatário. A delegação também lê allowance na view e a atualiza na execução.
- **Emissão.** O delta sobre \`mint\` reúne o papel de emissor, elegibilidade do destinatário, folga do supply, teto, gravação da trava e evento \`Issued\`. No cenário com saldo, a moeda consome ${format.format(issueWithReserve)} gas a mais que a cota na emissão e ${format.format(previewWithReserve)} na view \`canIssue\`. O caminho adicional lê o oráculo e seus slots de reserva, confere validade e calcula cobertura usando o supply e o contador de resgates. A diferença entre os contratos também inclui despacho e código gerado.
- **Resgate.** Papel de resgatador, ajuste da trava e evento \`Redeemed\`. O contador de resgates da moeda passa de zero a positivo. No resgate parcial, a moeda consome ${format.format(redeemWithCounter)} gas a mais que a cota, incluindo diferenças de código gerado.
- **Política e registro.** \`setPolicy\` checa o papel e os parâmetros, grava a política, incrementa a versão e emite evento. No registro, o papel de registrador, a validação de validade, o slot empacotado e os eventos determinam o custo. Revogar um slot preenchido e um slot já zerado são escritas diferentes.
- **Oráculo.** A submissão inclui hash EIP-712, recuperação da assinatura, papel do atestador, validade e sequência, consultas ao token, cálculo de cobertura e gravações do registro. O cenário mede atestação válida e coberta. A renovação muda o valor da reserva e os metadados, com marca de resgates zero em ambos os casos.
- **Mercado.** Oferta e proposta pagam pelos registros, contadores, hashes e eventos. A proposta lê versões de política. O delta de \`acceptProposal\` sobre OZ agrega guardas dos tokens, pré-validação, proteção de reentrância, conferência dos deltas de saldo, consumo das ordens e evento. No cenário com saldos existentes, o aceite custa ${format.format(combinedMarket)} gas a mais que as três transferências isoladas das moedas com guardas. Esse é um delta líquido entre caminhos, pois a pré-validação do mercado aquece acessos usados na transferência.

## Otimização proposta

Esta rodada mede o código de produção em sua forma atual. Um próximo experimento pode combinar a leitura da validade e do grupo no \`IdentityRegistry\` em uma chamada por carteira. A variante precisa preservar a prioridade dos motivos na função \`_check\` e medir o efeito usando os mesmos cenários. As diferenças observadas acima comparam operações e contratos. A proposta ainda carece de medição.

## Saída real de \`npm run gas\`

\`\`\`text
$ ${command}
${fullSuiteOutput}
\`\`\`${extraOutput}
`;

mkdirSync(reports, { recursive: true });
writeFileSync(join(reports, "gas.md"), markdown);
console.log("Relatório gerado em docs/reports/gas.md");
