// Manifesto do deployment (T1). Confere o deployment com checkDeployment e grava endereços,
// codehashes, papéis e parâmetros. Com --confirm-sepolia lê a Sepolia (somente leitura) a
// partir das variáveis GLINA_*; com --web grava também apps/web/src/data/deployment-t1.json,
// o único manifesto que a build da web aceita para o modo on-chain.
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { mkdir, rename, writeFile } from "node:fs/promises";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { keccak256 } from "viem";
import { checkDeployment } from "./lib/check-deployment.ts";
import { contractAddresses, deploymentContext, SEPOLIA_CHAIN_ID } from "./lib/deployment.ts";
import { policyNames, roleNames } from "./lib/deployment-parameters.ts";

const remote = process.argv.includes("--confirm-sepolia");
const web = process.argv.includes("--web");
if (web && !remote) throw new Error("--web só vale para o deployment Sepolia conferido (--confirm-sepolia).");

const context = await deploymentContext(remote, "read");
try {
  await checkDeployment(context);
  const { client, contracts, params, deployer } = context;
  const chainId = await client.getChainId();
  if (web && chainId !== SEPOLIA_CHAIN_ID) throw new Error("Manifesto web só para a chain ID Sepolia.");
  const addresses = contractAddresses(contracts);
  // Todas as leituras do manifesto usam o mesmo bloco.
  const blockNumber = await client.getBlockNumber({ cacheTime: 0 });
  const codehashes = Object.fromEntries(await Promise.all(Object.entries(addresses).map(async ([name, address]) => {
    const code = await client.getCode({ address, blockNumber });
    if (!code) throw new Error(`${name}: sem bytecode em ${address}.`);
    return [name, keccak256(code)];
  })));
  const manifest = {
    chainId,
    network: remote ? "sepolia" : "local",
    checkedAtBlock: String(blockNumber),
    source: gitSource(),
    deployer,
    addresses,
    codehashes,
    roles: Object.fromEntries(roleNames.map((role) => [role, params[role]])),
    policies: Object.fromEntries(policyNames.map((name) => [name, Object.fromEntries(
      Object.entries(params[name]).map(([field, value]) => [field, String(value)]))])),
    feeBps: params.feeBps,
    minimumCoverageBps: params.minimumCoverageBps,
  };
  const output = fileURLToPath(new URL(`../deployments/${manifest.network}-manifest.json`, import.meta.url));
  await writeAtomic(output, manifest);
  console.log(`Manifesto | deployments/${manifest.network}-manifest.json | ${Object.keys(addresses).length} contratos conferidos`);
  if (web) {
    const webManifest = fileURLToPath(new URL("../../apps/web/src/data/deployment-t1.json", import.meta.url));
    await writeAtomic(webManifest, { chainId, addresses });
    console.log("Manifesto web | apps/web/src/data/deployment-t1.json");
  }
} finally {
  await context.connection.close();
}

function gitSource() {
  // Arquivos que alteram o que é implantado ou conferido, relativos a contracts/.
  const cwd = fileURLToPath(new URL("..", import.meta.url));
  const paths = ["src", "ignition/modules", "hardhat.config.ts", "scripts", "package.json", "package-lock.json"];
  try {
    const commit = execFileSync("git", ["rev-parse", "HEAD"], { cwd, encoding: "utf8" }).trim();
    const dirty = execFileSync("git", ["status", "--porcelain", "--untracked-files=all", "--", ...paths],
      { cwd, encoding: "utf8" }).trim() !== "";
    return { commit, dirty };
  } catch {
    return { commit: "desconhecido", dirty: true };
  }
}

async function writeAtomic(path: string, value: unknown) {
  await mkdir(dirname(path), { recursive: true });
  const temp = `${path}.${randomUUID()}.tmp`;
  await writeFile(temp, JSON.stringify(value, null, 2) + "\n", { flag: "wx" });
  await rename(temp, path);
}
