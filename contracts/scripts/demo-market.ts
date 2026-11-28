// Demonstração do mercado e do lastro (T1, lacuna G2 da auditoria P0).
//
// Localmente (padrão) implanta o módulo na rede EDR em processo e executa o fluxo inteiro:
// credenciais, atestações de reserva, emissão, oferta, proposta, aceite com liquidação
// atômica em três pernas, déficit de reserva com emissão bloqueada e restauração.
// Em Sepolia exige --confirm-sepolia, terminal interativo, endereços implantados e as chaves
// do registrador, emissor, atestador, vendedor e comprador no keystore do Hardhat. Cada
// transação passa pela aprovação do network-gate (digite ENVIAR).
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { access, mkdir, rename, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { isAddressEqual, parseEventLogs, type Address, type Hash } from "viem";
import { checkDeployment } from "./lib/check-deployment.ts";
import { deploymentContext } from "./lib/deployment.ts";
import { localAccounts, requiredAddress, roleNames } from "./lib/deployment-parameters.ts";

const remote = process.argv.includes("--confirm-sepolia");
const assetCode = (process.argv.find((arg) => arg.startsWith("--asset="))?.slice(8) ?? "EUR").toUpperCase();
if (assetCode !== "EUR" && assetCode !== "USD" && assetCode !== "GBP") throw new Error("Use --asset=EUR, USD ou GBP.");
if (remote && (!process.stdin.isTTY || !process.stdout.isTTY)) throw new Error("Abra um terminal interativo para Sepolia.");

// Exemplo do SPEC: 100,00 unidades da moeda estrangeira a R$ 5,85 por unidade.
const QUANTITY = 10_000n;
const PRICE = 585n;
const DAY = 86_400n;
const REASON_OK = 0;
const REASON_INSUFFICIENT_COVERAGE = 15;

const destination = fileURLToPath(new URL(`../deployments/${remote ? "sepolia" : "local"}-demo-mercado.json`, import.meta.url));
if (remote && await access(destination).then(() => true, () => false)) {
  throw new Error("Já existe deployments/sepolia-demo-mercado.json. Arquive o arquivo anterior antes de outra execução.");
}

const context = await deploymentContext(remote, "demo");
try {
  await runDemo(context);
} finally {
  await context.connection.close();
}

async function runDemo(ctx: Awaited<ReturnType<typeof deploymentContext>>) {
  const { connection, client, contracts, params, deployer } = ctx;
  await checkDeployment(ctx);
  const { identity, brl, oracle, market } = contracts;
  const key = assetCode.toLowerCase() as "eur" | "usd" | "gbp";
  const asset = contracts[key];
  const assetPolicy = params[`${key}Policy`];

  const seller = remote ? requiredAddress(process.env.DEMO_SELLER, "DEMO_SELLER") : localAccounts[12];
  const buyer = remote ? requiredAddress(process.env.DEMO_BUYER, "DEMO_BUYER") : localAccounts[13];
  const treasury = params.treasury;
  const privileged = [deployer, ...roleNames.map((role) => params[role])];
  assert(!isAddressEqual(seller, buyer), "Vendedor e comprador devem ser carteiras distintas.");
  assert(![seller, buyer].some((wallet) => privileged.some((p) => isAddressEqual(p, wallet)) ||
    (remote && localAccounts.includes(wallet))), "Use carteiras dedicadas à demonstração.");

  const wallets = await connection.viem.getWalletClients();
  const signerFor = (address: Address) => {
    const signer = wallets.find(({ account }) => isAddressEqual(account.address, address));
    if (!signer) throw new Error(`Signer ausente no keystore: ${address}.`);
    return signer;
  };
  const registrar = signerFor(params.registrar);
  const issuer = signerFor(params.issuer);
  const attestor = signerFor(params.attestor);
  const sellerWallet = signerFor(seller);
  const buyerWallet = signerFor(buyer);

  const chainId = await client.getChainId();
  const evidence: Record<string, unknown> = {
    scope: { chainId, mode: remote ? "sepolia" : "local", asset: assetCode, market: market.address,
      brl: brl.address, assetAddress: asset.address, oracle: oracle.address, seller, buyer, treasury },
    steps: [] as unknown[],
  };
  const steps = evidence.steps as Record<string, unknown>[];

  // Carência: a demonstração local avança o relógio; em Sepolia exige carência zero.
  const lockup = [params.brlPolicy.lockupSeconds, assetPolicy.lockupSeconds].reduce((a, b) => (a > b ? a : b));
  if (remote && lockup > 0n) throw new Error("A demonstração em Sepolia exige lockupSeconds 0 em BRL e no ativo.");

  // 1. Credenciais num grupo aceito pelas duas políticas (vendedor, comprador e tesouraria).
  const mask = params.brlPolicy.allowedGroups & assetPolicy.allowedGroups;
  assert(mask !== 0n, "Nenhum grupo aceito ao mesmo tempo por BRL e pelo ativo.");
  const group = Array.from({ length: 256 }, (_, position) => position).find((p) => (mask & (1n << BigInt(p))) !== 0n)!;
  const expiry = (await client.getBlock()).timestamp + lockup + 7n * DAY;
  for (const [label, wallet] of [["vendedor", seller], ["comprador", buyer], ["tesouraria", treasury]] as const) {
    const [verified, currentGroup, expires] = await identity.read.credentialOf([wallet]);
    if (verified && currentGroup === group && expires >= expiry - DAY) continue;
    await send(`credencial-${label}`, registrar.writeContract({
      address: identity.address, abi: identity.abi, functionName: "issue", args: [wallet, group, expiry],
    }), "success", { wallet, group, expiry: String(expiry) });
  }

  // 2. Valores do negócio pela regra do contrato.
  const decimals = BigInt(await asset.read.decimals());
  const feeBps = BigInt(await market.read.feeBps());
  const gross = ceilDiv(QUANTITY * PRICE, 10n ** decimals);
  const fee = ceilDiv(gross * feeBps, 10_000n);
  if (feeBps === 100n) assert.deepEqual([gross, fee], [58_500n, 585n], "Exemplo do SPEC: bruto 585,00 e tarifa 5,85.");

  // 3. Lastro atestado antes da emissão (R10) e emissão fictícia.
  const buyerTopUp = positive(gross + fee - await brl.read.balanceOf([buyer]));
  const sellerTopUp = positive(QUANTITY - await asset.read.balanceOf([seller]));
  for (const [token, code, wallet, amount] of [[brl, "BRL", buyer, buyerTopUp], [asset, assetCode, seller, sellerTopUp]] as const) {
    if (amount === 0n) continue;
    await attest(token, code, await requiredReserve(token, amount), `atestacao-${code}`, "covered");
    const [allowed, reason] = await token.read.canIssue([wallet, amount]);
    assert.deepEqual([allowed, reason], [true, REASON_OK], `${code}: emissão bloqueada (reason=${reason}).`);
    await send(`emissao-${code}`, issuer.writeContract({
      address: token.address, abi: token.abi, functionName: "issue", args: [wallet, amount],
    }), "success", { to: wallet, amount: String(amount) });
  }
  if (!remote && lockup > 0n) {
    await connection.provider.request({ method: "evm_increaseTime", params: [Number(lockup)] });
    await connection.provider.request({ method: "evm_mine" });
  }

  // 4. Oferta do vendedor.
  const deadline = (await client.getBlock()).timestamp + DAY;
  await send("aprovacao-ativo", sellerWallet.writeContract({
    address: asset.address, abi: asset.abi, functionName: "approve", args: [market.address, QUANTITY],
  }), "success");
  const offerReceipt = await send("oferta", sellerWallet.writeContract({
    address: market.address, abi: market.abi, functionName: "postOffer", args: [asset.address, QUANTITY, PRICE, deadline],
  }), "success", { quantity: String(QUANTITY), askPrice: String(PRICE) });
  const [posted] = parseEventLogs({ abi: market.abi, logs: offerReceipt.logs, eventName: "OfferPosted" });
  const offerId = posted.args.offerId;
  const offerHash = await market.read.offerHash([offerId]);

  // 5. Proposta do comprador com os compromissos de política e tarifa vigentes.
  const commitments = await market.read.proposalCommitments([asset.address]);
  await send("aprovacao-brl", buyerWallet.writeContract({
    address: brl.address, abi: brl.abi, functionName: "approve", args: [market.address, gross + fee],
  }), "success");
  const proposalReceipt = await send("proposta", buyerWallet.writeContract({
    address: market.address, abi: market.abi, functionName: "submitProposal",
    args: [offerId, offerHash, PRICE, fee, deadline, commitments],
  }), "success", { offerId: String(offerId), price: String(PRICE), maxFee: String(fee) });
  const [submitted] = parseEventLogs({ abi: market.abi, logs: proposalReceipt.logs, eventName: "ProposalSubmitted" });
  const proposalId = submitted.args.proposalId;
  assert.deepEqual(await market.read.quote([proposalId]), [gross, fee], "Cotação divergente do cálculo local.");
  const termsHash = await market.read.termsHash([proposalId]);

  // 6. Aceite: três pernas atômicas (ativo, pagamento, tarifa).
  const before = await balances();
  const settleReceipt = await send("aceite", sellerWallet.writeContract({
    address: market.address, abi: market.abi, functionName: "acceptProposal", args: [proposalId, termsHash],
  }), "success", { proposalId: String(proposalId), gross: String(gross), fee: String(fee) });
  const settled = parseEventLogs({ abi: market.abi, logs: settleReceipt.logs, eventName: "Settled" });
  assert.equal(settled.length, 1, "Um evento Settled por aceite.");
  const after = await balances();
  assert.deepEqual(after, {
    sellerAsset: before.sellerAsset - QUANTITY, buyerAsset: before.buyerAsset + QUANTITY,
    sellerBrl: before.sellerBrl + gross, buyerBrl: before.buyerBrl - gross - fee,
    treasuryBrl: before.treasuryBrl + fee, marketAsset: 0n, marketBrl: 0n,
  }, "Saldos após a liquidação divergem das três pernas.");
  steps.at(-1)!.balancesBefore = stringify(before);
  steps.at(-1)!.balancesAfter = stringify(after);
  await save();

  // 7. Déficit de reserva: a atestação é registrada e a emissão passa a falhar.
  const shortfall = (await requiredReserve(asset, 0n)) - 1n;
  await attest(asset, assetCode, shortfall, `deficit-${assetCode}`, "deficit");
  const [allowed, reason] = await asset.read.canIssue([seller, 1n]);
  assert.deepEqual([allowed, reason], [false, REASON_INSUFFICIENT_COVERAGE], "Emissão deveria estar bloqueada por cobertura.");
  const supplyBefore = await asset.read.totalSupply();
  await send(`emissao-bloqueada-${assetCode}`, issuer.writeContract({
    address: asset.address, abi: asset.abi, functionName: "issue", args: [seller, 1n], gas: 200_000n,
  }), "reverted", { canIssue: { allowed, reason } });
  assert.equal(await asset.read.totalSupply(), supplyBefore, "Emissão revertida não pode alterar a oferta.");

  // 8. Restauração: nova atestação suficiente libera a emissão de novo.
  await attest(asset, assetCode, await requiredReserve(asset, 1n), `restauracao-${assetCode}`, "restored");
  assert.deepEqual(await asset.read.canIssue([seller, 1n]), [true, REASON_OK], "Emissão deveria voltar a ser permitida.");

  console.log(`Evidências | deployments/${remote ? "sepolia" : "local"}-demo-mercado.json`);
  console.log(`Demonstração OK | ${assetCode} | bruto=${gross} tarifa=${fee} | déficit bloqueou a emissão e a restauração a liberou.`);

  async function balances() {
    const [sellerAsset, buyerAsset, sellerBrl, buyerBrl, treasuryBrl, marketAsset, marketBrl] = await Promise.all([
      asset.read.balanceOf([seller]), asset.read.balanceOf([buyer]), brl.read.balanceOf([seller]),
      brl.read.balanceOf([buyer]), brl.read.balanceOf([treasury]), asset.read.balanceOf([market.address]),
      brl.read.balanceOf([market.address]),
    ]);
    return { sellerAsset, buyerAsset, sellerBrl, buyerBrl, treasuryBrl, marketAsset, marketBrl };
  }

  async function requiredReserve(token: typeof brl, extra: bigint) {
    const [supply, coverage] = await Promise.all([token.read.totalSupply(), token.read.minCoverageBps()]);
    return ceilDiv((supply + extra) * coverage, 10_000n);
  }

  async function attest(token: typeof brl, code: string, reserve: bigint, label: string,
                        expected: "covered" | "deficit" | "restored") {
    const record = await oracle.read.reserveOf([token.address]);
    const issuedAt = (await client.getBlock()).timestamp;
    const message = {
      token: token.address, reserve, redeemedMark: await token.read.totalRedeemed(),
      sequence: record.sequence + 1n, issuedAt, validUntil: issuedAt + DAY,
    };
    const signature = await attestor.signTypedData({
      account: attestor.account,
      domain: { name: "Glina ReserveOracle", version: "1", chainId, verifyingContract: oracle.address },
      types: {
        Attestation: [
          { name: "token", type: "address" }, { name: "reserve", type: "uint256" },
          { name: "redeemedMark", type: "uint256" }, { name: "sequence", type: "uint64" },
          { name: "issuedAt", type: "uint64" }, { name: "validUntil", type: "uint64" },
        ],
      },
      primaryType: "Attestation",
      message,
    });
    const receipt = await send(label, attestor.writeContract({
      address: oracle.address, abi: oracle.abi, functionName: "submit", args: [message, signature],
    }), "success", { token: code, reserve: String(reserve), sequence: String(message.sequence) });
    const deficits = parseEventLogs({ abi: oracle.abi, logs: receipt.logs, eventName: "ReserveDeficit" }).length;
    const restored = parseEventLogs({ abi: oracle.abi, logs: receipt.logs, eventName: "ReserveRestored" }).length;
    assert.deepEqual([deficits, restored], expected === "deficit" ? [1, 0] : expected === "restored" ? [0, 1] : [0, 0],
      `${label}: eventos de lastro inesperados.`);
    const status = await token.read.reserveStatus();
    assert.equal(status.covered, expected !== "deficit", `${label}: cobertura inesperada.`);
    Object.assign(steps.at(-1)!, { deficitEvents: deficits, restoredEvents: restored, covered: status.covered,
      required: String(status.required), maxIssuable: String(status.maxIssuable) });
    await save();
    return receipt;
  }

  async function send(label: string, pending: Promise<Hash>, expected: "success" | "reverted", details = {}) {
    const hash = await pending;
    console.log(`Envio | etapa=${label} tx=${hash}`);
    const receipt = await client.waitForTransactionReceipt({ hash, confirmations: remote ? 2 : 1, timeout: 180_000 });
    console.log(`Recibo | etapa=${label} status=${receipt.status} bloco=${receipt.blockNumber} gas=${receipt.gasUsed}`);
    assert.equal(receipt.transactionHash, hash, "O hash minerado deve ser o hash autorizado.");
    assert.equal(receipt.status, expected, `${label}: status inesperado.`);
    steps.push({
      step: label, ...details, hash, status: receipt.status, block: String(receipt.blockNumber),
      gasUsed: String(receipt.gasUsed), ...(remote ? { explorer: `https://sepolia.etherscan.io/tx/${hash}` } : {}),
    });
    await save();
    return receipt;
  }

  async function save() {
    await mkdir(dirname(destination), { recursive: true });
    const temp = `${destination}.${randomUUID()}.tmp`;
    await writeFile(temp, JSON.stringify(evidence, (_, value) => (typeof value === "bigint" ? String(value) : value), 2) + "\n", { flag: "wx" });
    await rename(temp, destination);
  }
}

function ceilDiv(a: bigint, b: bigint) {
  return a === 0n ? 0n : (a - 1n) / b + 1n;
}

function positive(value: bigint) {
  return value > 0n ? value : 0n;
}

function stringify(values: Record<string, bigint>) {
  return Object.fromEntries(Object.entries(values).map(([name, value]) => [name, String(value)]));
}
