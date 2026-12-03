// Compara o runtime implantado na Sepolia com os artefatos do Ignition.
// Somente leitura (eth_chainId, eth_getCode); nenhuma chave ou transacao.
// Uso: node scripts/check-sepolia-bytecode.mjs [--rpc URL] [--out arquivo.json]
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const dir = join(root, "ignition", "deployments", "chain-11155111");
const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : fallback;
};
const rpcUrl = opt("--rpc", "https://ethereum-sepolia-rpc.publicnode.com");
const out = opt("--out", null);

async function rpc(method, params) {
  const res = await fetch(rpcUrl, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  });
  const body = await res.json();
  if (body.error) throw new Error(`${method}: ${body.error.message}`);
  return body.result;
}

const hex = (h) => Buffer.from(h.replace(/^0x/, ""), "hex");
const metadata = (b) => b.subarray(b.length - 2 - b.readUInt16BE(b.length - 2));

const chainId = Number(await rpc("eth_chainId", []));
if (chainId !== 11155111) throw new Error(`rede inesperada: ${chainId}`);

const addresses = JSON.parse(readFileSync(join(dir, "deployed_addresses.json"), "utf8"));
const rows = [];
for (const [key, address] of Object.entries(addresses)) {
  const art = JSON.parse(readFileSync(join(dir, "artifacts", `${key}.json`), "utf8"));
  const local = hex(art.deployedBytecode);
  const chain = hex(await rpc("eth_getCode", [address, "latest"]));
  let slots = 0;
  for (const refs of Object.values(art.immutableReferences ?? {})) {
    for (const { start, length } of refs) {
      local.fill(0, start, start + length);
      chain.fill(0, start, start + length);
      slots += 1;
    }
  }
  const row = {
    contrato: key,
    endereco: address,
    bytes: chain.length,
    igual_mascarando_imutaveis: local.equals(chain),
    metadados_iguais: chain.length > 2 && metadata(local).equals(metadata(chain)),
    referencias_imutaveis: slots,
  };
  rows.push(row);
  console.log(`${key.padEnd(32)} ${address} ${row.bytes} B igual=${row.igual_mascarando_imutaveis} metadados=${row.metadados_iguais}`);
}
if (out) writeFileSync(out, JSON.stringify({ chainId, rpc: rpcUrl, contratos: rows }, null, 2) + "\n");
if (!rows.every((r) => r.igual_mascarando_imutaveis && r.metadados_iguais)) process.exit(1);
