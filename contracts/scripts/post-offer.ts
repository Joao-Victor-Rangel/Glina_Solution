// Publica uma oferta aberta no mercado da Sepolia para demonstrar o assistente de proposta.
//
// Usa as carteiras de demonstração já presentes no keystore (sem emissão nem atestação):
// quem vende é a carteira de demonstração com saldo livre do ativo, e a outra deve conseguir
// comprar pelo preço pedido. O script confere isso por leitura antes de enviar, mostra o plano,
// pede PUBLICAR e cada transação ainda passa pelo network-gate (ENVIAR). São no máximo duas:
// autorização do mercado a entregar o ativo e a publicação da oferta.
//
//   node scripts/post-offer.ts --confirm-sepolia --asset=EUR --price=570 --days=30
//
// `--price` é o preço mínimo por unidade em centavos de BRL. A quantidade é todo o saldo livre.
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { createInterface } from "node:readline/promises";
import { fileURLToPath } from "node:url";
import { isAddressEqual, parseEventLogs, type Address, type Hash } from "viem";
import { checkDeployment } from "./lib/check-deployment.ts";
import { deploymentContext } from "./lib/deployment.ts";
import { requiredAddress } from "./lib/deployment-parameters.ts";

const arg = (name: string) => process.argv.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3);
if (!process.argv.includes("--confirm-sepolia")) throw new Error("Este script só roda em Sepolia: use --confirm-sepolia.");
if (!process.stdin.isTTY || !process.stdout.isTTY) throw new Error("Abra um terminal interativo para Sepolia.");
const assetCode = (arg("asset") ?? "EUR").toUpperCase();
if (assetCode !== "EUR" && assetCode !== "USD" && assetCode !== "GBP") throw new Error("Use --asset=EUR, USD ou GBP.");
const price = BigInt(arg("price") ?? "570");
const days = BigInt(arg("days") ?? "30");
if (price <= 0n || price > 100_000n) throw new Error("--price deve estar entre 1 e 100000 centavos.");
if (days < 1n || days > 89n) throw new Error("--days deve estar entre 1 e 89.");

const DAY = 86_400n;
const REASON = ["OK", "PAUSED", "SENDER_NOT_APPROVED", "RECIPIENT_NOT_APPROVED", "SENDER_JURISDICTION",
  "RECIPIENT_JURISDICTION", "LOCKUP_ACTIVE", "CONCENTRATION_EXCEEDED", "INSUFFICIENT_BALANCE", "INVALID_ADDRESS"];
const destination = fileURLToPath(new URL("../deployments/sepolia-oferta-aberta.json", import.meta.url));

const ctx = await deploymentContext(true, "demo");
try {
  await run();
} finally {
  await ctx.connection.close();
}

async function run() {
  const { connection, client, contracts } = ctx;
  const chainId = await client.getChainId();
  await checkDeployment(ctx);
  const { brl, market } = contracts;
  const asset = contracts[assetCode.toLowerCase() as "eur" | "usd" | "gbp"];
  const demo = [requiredAddress(process.env.DEMO_SELLER, "DEMO_SELLER"), requiredAddress(process.env.DEMO_BUYER, "DEMO_BUYER")];
  assert(!isAddressEqual(demo[0], demo[1]), "As carteiras de demonstração devem ser distintas.");

  // Vendedor: a carteira de demonstração com mais saldo livre do ativo.
  const free = await Promise.all(demo.map((wallet) => asset.read.unlockedBalanceOf([wallet])));
  const [seller, buyer] = free[0] >= free[1] ? demo : [demo[1], demo[0]];
  const quantity = free[0] >= free[1] ? free[0] : free[1];
  assert(quantity > 0n, `Nenhuma carteira de demonstração tem ${assetCode} livre para vender.`);

  assert(!await market.read.paused(), "Mercado pausado.");
  assert(await market.read.isListed([asset.address]), `${assetCode} não está listado no mercado.`);
  const feeBps = BigInt(await market.read.feeBps());
  const treasury = await market.read.feeRecipient() as Address;
  const gross = ceilDiv(quantity * price, 100n);
  const fee = ceilDiv(gross * feeBps, 10_000n);

  // As três pernas que o aceite vai mover, conferidas antes de publicar.
  const legs = [
    ["ativo", asset, seller, buyer, quantity],
    ["pagamento", brl, buyer, seller, gross],
    ["tarifa", brl, buyer, treasury, fee],
  ] as const;
  for (const [label, token, from, to, amount] of legs) {
    const [ok, reason] = await token.read.canTransfer([from, to, amount]);
    assert(ok, `Perna ${label} bloqueada: ${REASON[Number(reason)] ?? reason}.`);
  }
  const buyerFree = await brl.read.unlockedBalanceOf([buyer]);
  assert(buyerFree >= gross + fee, `O comprador tem ${buyerFree} centavos livres e precisaria de ${gross + fee}.`);

  const allowance = await asset.read.allowance([seller, market.address]);
  const expiry = (await client.getBlock()).timestamp + days * DAY;
  console.log("Oferta | plano em Sepolia", {
    ativo: assetCode, quantidade: String(quantity), precoPedido: String(price), vendedor: seller,
    compradorPossivel: buyer, bruto: String(gross), tarifa: String(fee), totalComprador: String(gross + fee),
    validadeDias: String(days), autorizacao: allowance >= quantity ? "já existe" : "será enviada",
  });
  await confirm("PUBLICAR", "Digite PUBLICAR para enviar este plano em Sepolia: ");

  const wallets = await connection.viem.getWalletClients();
  const sellerWallet = wallets.find(({ account }) => isAddressEqual(account.address, seller));
  if (!sellerWallet) throw new Error(`Signer ausente no keystore: ${seller}.`);

  const evidence = await readFile(destination, "utf8").then(JSON.parse, (error) => {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return { scope: { chainId, market: market.address }, offers: [] };
    throw error;
  }) as { offers: Record<string, unknown>[] };
  const record: Record<string, unknown> = { asset: assetCode, assetAddress: asset.address, seller,
    quantity: String(quantity), askPrice: String(price), expiry: String(expiry), steps: [] as unknown[] };
  evidence.offers.push(record);
  const steps = record.steps as Record<string, unknown>[];

  if (allowance < quantity) {
    await send("aprovacao-ativo", () => sellerWallet.writeContract({
      address: asset.address, abi: asset.abi, functionName: "approve", args: [market.address, quantity],
    }));
  }
  const receipt = await send("oferta", () => sellerWallet.writeContract({
    address: market.address, abi: market.abi, functionName: "postOffer", args: [asset.address, quantity, price, expiry],
  }));
  const [posted] = parseEventLogs({ abi: market.abi, logs: receipt.logs, eventName: "OfferPosted" });
  record.offerId = String(posted.args.offerId);
  await save();
  console.log(`Oferta #${record.offerId} aberta: ${quantity} unidades mínimas de ${assetCode} a ${price} centavos.`);

  async function send(label: string, write: () => Promise<Hash>) {
    const hash = await write();
    console.log(`Envio | etapa=${label} tx=${hash}`);
    const step: Record<string, unknown> = { step: label, hash, status: "pending",
      explorer: `https://sepolia.etherscan.io/tx/${hash}` };
    steps.push(step);
    await save();
    const mined = await client.waitForTransactionReceipt({ hash, confirmations: 2, timeout: 180_000 });
    console.log(`Recibo | etapa=${label} status=${mined.status} bloco=${mined.blockNumber}`);
    Object.assign(step, { status: mined.status, block: String(mined.blockNumber) });
    await save();
    assert.equal(mined.status, "success", `${label}: transação revertida.`);
    return mined;
  }

  async function save() {
    await mkdir(dirname(destination), { recursive: true });
    const temp = `${destination}.${randomUUID()}.tmp`;
    await writeFile(temp, JSON.stringify(evidence, null, 2) + "\n", { flag: "wx" });
    await rename(temp, destination);
  }
}

async function confirm(word: string, question: string) {
  const input = createInterface({ input: process.stdin, output: process.stdout });
  try {
    if (await input.question(question) !== word) throw new Error("Publicação interrompida pelo operador.");
  } finally {
    input.close();
  }
}

function ceilDiv(a: bigint, b: bigint) {
  return a === 0n ? 0n : (a - 1n) / b + 1n;
}
