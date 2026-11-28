import assert from "node:assert/strict";
import { mkdir, open, readFile, rename, unlink, writeFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { encodeEventTopics, getAddress, isAddressEqual, type Address, type Hash } from "viem";
import { checkDeployment } from "./lib/check-deployment.ts";
import { deploymentContext } from "./lib/deployment.ts";
import { isLocalAccount, localAccounts, requiredAddress, roleNames } from "./lib/deployment-parameters.ts";

const remote = process.argv.includes("--confirm-sepolia");
const stage = process.argv.find((arg) => arg.startsWith("--stage="))?.slice(8) ?? "all";
if (!["all", "setup", "success", "failure"].includes(stage) || (!remote && stage !== "all")) {
  throw new Error("Use all localmente, ou --stage=setup|success|failure|all em Sepolia.");
}
if (remote && (!process.stdin.isTTY || !process.stdout.isTTY)) throw new Error("Abra um terminal interativo para Sepolia.");

const destination = fileURLToPath(new URL(`../deployments/${remote ? "sepolia" : "local"}-evidencias.json`, import.meta.url));
const lockPath = `${destination}.lock`;
if (remote) await mkdir(dirname(destination), { recursive: true });
const lock = remote ? await open(lockPath, "wx") : undefined;
try {
  const context = await deploymentContext(remote, "smoke");
  try {
    await runSmoke(context);
  } finally {
    await context.connection.close();
  }
} finally {
  if (lock) {
    await lock.close();
    await unlink(lockPath);
  }
}

async function runSmoke(context: Awaited<ReturnType<typeof deploymentContext>>) {
  const { connection, client, contracts: { share, identity }, params, deployer } = context;
  await checkDeployment(context);
  const sender = remote ? requiredAddress(process.env.SMOKE_SENDER, "SMOKE_SENDER") : localAccounts[9];
  const recipient = remote ? requiredAddress(process.env.SMOKE_RECIPIENT, "SMOKE_RECIPIENT") : localAccounts[10];
  const blocked = remote ? requiredAddress(process.env.SMOKE_BLOCKED_RECIPIENT, "SMOKE_BLOCKED_RECIPIENT") : localAccounts[11];
  const actors = [sender, recipient, blocked];
  const privileged = [deployer, ...roleNames.map((role) => params[role])];
  assert.equal(new Set(actors.map((wallet) => getAddress(wallet))).size, actors.length, "Use três carteiras fictícias distintas.");
  assert(!actors.some((wallet) => privileged.some((address) => isAddressEqual(address, wallet)) ||
    (remote && isLocalAccount(wallet))),
    "Use carteiras dedicadas à demonstração.");
  const signerFor = async (address: Address) => {
    const signer = (await connection.viem.getWalletClients()).find(({ account }) => isAddressEqual(account.address, address));
    if (!signer) throw new Error(`Signer ausente no keystore: ${address}.`);
    return signer;
  };
  const chainId = await client.getChainId();
  const scope = { chainId, mode: remote ? "sepolia" : "local", identity: identity.address, share: share.address, sender, recipient, blocked };
  let evidence: Record<string, unknown> = { scope };
  if (remote) {
    try {
      evidence = JSON.parse(await readFile(destination, "utf8"));
      const saved = evidence.scope as typeof scope;
      assert.deepEqual({ ...saved, identity: getAddress(saved.identity), share: getAddress(saved.share),
        sender: getAddress(saved.sender), recipient: getAddress(saved.recipient), blocked: getAddress(saved.blocked) },
      scope, "Arquive o JSON anterior antes de usar outra configuração.");
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    }
    for (const kind of ["success", "failure"]) {
      if ((stage === kind || stage === "all") && evidence[kind]) {
        throw new Error(`Já existe evidência de ${kind}. Selecione a etapa pendente.`);
      }
    }
  }

  assert.equal(await identity.read.isVerified([blocked]), false, "Destinatário inválido já verificado.");
  if (stage === "all" || stage === "setup") {
    const registrar = await signerFor(params.registrar);
    const issuer = await signerFor(params.issuer);
    const mask = params.sharePolicy.allowedGroups;
    const group = Array.from({ length: 256 }, (_, position) => position)
      .find((position) => (mask & (1n << BigInt(position))) !== 0n)!;
    const credentialExpiry = (await client.getBlock()).timestamp + params.sharePolicy.lockupSeconds + 86_400n;
    assert(params.sharePolicy.lockupSeconds < 729n * 86_400n, "Carência longa demais para preparar a demonstração.");
    for (const wallet of [sender, recipient]) {
      const [verified, currentGroup, expires] = await identity.read.credentialOf([wallet]);
      if (verified && currentGroup === group && expires >= credentialExpiry - 3600n) continue;
      console.log(`Credencial fictícia | carteira=${wallet} grupo=${group} expira=${credentialExpiry}`);
      await wait("Credencial", await registrar.writeContract({
        address: identity.address, abi: identity.abi, functionName: "issue", args: [wallet, group, credentialExpiry],
      }), "success");
    }
    const balance = await share.read.balanceOf([sender]);
    if (balance === 0n) {
      const [allowed, reason] = await share.read.canIssue([sender, 10n]);
      assert(allowed, `Emissão de cotas bloqueada: reason=${reason}`);
      console.log(`Emissão fictícia | carteira=${sender} cotas=10`);
      await wait("Emissão", await issuer.writeContract({
        address: share.address, abi: share.abi, functionName: "issue", args: [sender, 10n],
      }), "success");
    } else {
      assert(balance >= 2n, "Saldo anterior insuficiente para as duas transferências.");
      console.log(`Emissão anterior encontrada | cotas=${balance}`);
    }
    if (!remote && params.sharePolicy.lockupSeconds > 0n) {
      await connection.provider.request({ method: "evm_increaseTime", params: [Number(params.sharePolicy.lockupSeconds)] });
      await connection.provider.request({ method: "evm_mine" });
    }
  }

  const transfer = async (kind: "success" | "failure", to: Address) => {
    const amount = 1n;
    const before = await balances(to);
    const [allowed, reason] = await share.read.canTransfer([sender, to, amount]);
    const valid = kind === "success";
    const gas = valid ? undefined : 150_000n;
    console.log(`canTransfer | etapa=${kind} permitido=${allowed} reason=${reason}`);
    assert.deepEqual([allowed, reason], valid ? [true, 0] : [false, 3],
      "Pré-validação divergente. Se houver carência, aguarde e execute a etapa de transferência.");
    const signer = await signerFor(sender);
    const hash = await signer.writeContract({
      address: share.address, abi: share.abi, functionName: "transfer", args: [to, amount], gas,
    });
    const receipt = await wait(kind, hash, valid ? "success" : "reverted");
    const [eventTopic] = encodeEventTopics({ abi: share.abi, eventName: "Transfer" });
    const events = receipt.logs.filter((log) => isAddressEqual(log.address, share.address) && log.topics[0] === eventTopic);
    const after = await balances(to);
    assert.deepEqual(after, valid ? [before[0] - amount, before[1] + amount, before[2]] : before);
    assert.equal(receipt.logs.length === 0, !valid, "A transferência revertida não pode deixar eventos.");
    assert.equal(events.length, valid ? 1 : 0);

    evidence[kind] = {
      to, amount: String(amount), canTransfer: { allowed, reason }, gasLimit: gas?.toString(),
      hash: receipt.transactionHash, status: receipt.status, block: String(receipt.blockNumber),
      gasUsed: String(receipt.gasUsed), transferEvents: events.length,
      balancesBefore: before.map(String), balancesAfter: after.map(String),
      ...(remote ? { explorer: `https://sepolia.etherscan.io/tx/${receipt.transactionHash}` } : {}),
    };
    await mkdir(dirname(destination), { recursive: true });
    const temp = `${destination}.${randomUUID()}.tmp`;
    await writeFile(temp, JSON.stringify(evidence, null, 2) + "\n", { flag: "wx" });
    await rename(temp, destination);
  };

  if (stage === "all" || stage === "success") await transfer("success", recipient);
  if (stage === "all" || stage === "failure") await transfer("failure", blocked);
  if (stage !== "setup") console.log(`Evidências | deployments/${remote ? "sepolia" : "local"}-evidencias.json`);

  function balances(to: Address) {
    return Promise.all([share.read.balanceOf([sender]), share.read.balanceOf([to]), share.read.totalSupply()]);
  }
  async function wait(label: string, hash: Hash, expected: "success" | "reverted") {
    console.log(`Envio | etapa=${label} tx=${hash}`);
    const receipt = await client.waitForTransactionReceipt({ hash, confirmations: remote ? 2 : 1, timeout: 180_000 });
    console.log(`Recibo | etapa=${label} status=${receipt.status} bloco=${receipt.blockNumber} gas=${receipt.gasUsed}`);
    assert.equal(receipt.transactionHash, hash, "O hash minerado deve ser o hash autorizado.");
    assert.equal(receipt.status, expected);
    return receipt;
  }
}
