import { execFileSync } from "node:child_process";
import { lstatSync, readFileSync } from "node:fs";
import { join } from "node:path";

const root = execFileSync("git", ["rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim();
const files = new Set(execFileSync("git", ["ls-files", "-z", "--cached", "--others", "--exclude-standard"], {
  cwd: root, encoding: "utf8", maxBuffer: 32 * 1024 * 1024,
}).split("\0").filter(Boolean));

const rules = [
  ["OpenAI", /\bsk-(?:(?:proj|svcacct|admin)-)?[A-Za-z0-9_-]{20,}\b/],
  ["Alchemy URL", /https?:\/\/[^\s/@]+\.alchemy\.com\/v2\/[A-Za-z0-9_-]{12,}/i],
  ["GitHub token", /\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,})\b/],
  ["AWS access key", /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/],
  ["PEM private key", /-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----/],
  ["database user/password URL", /\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?):\/\/[^:\s/@]+:[^\s/@]+@/i],
  ["credential assignment", /^\s*(?:export\s+)?["']?(?:[A-Z0-9_]*PRIVATE_KEY|OPENAI_API_KEY|ETHERSCAN_API_KEY|TENDERLY_ACCESS_KEY|VERCEL_TOKEN|RAILWAY_TOKEN)["']?\s*[:=]\s*["']?[A-Za-z0-9_-]{12,}(?:["']|\s|,|$)/i],
];
const hex64 = /\b(?:0x)?[a-fA-F0-9]{64}\b/g;
const curveOrder = "0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFE" + "BAAEDCE6AF48A03BBFD25E8CD0364141";

// Constantes publicas (nao sao segredos): sementes de fuzz, slot ERC-7201 do
// ReentrancyGuard da OpenZeppelin 5 e topico keccak de um evento do mercado.
const publicConstants = new Map([
  ["0x501f9d6ffeb87ba96742e8dd2ae60f5c2adc6b478ea59f97a1c1f62211281028", "semente de fuzz do perfil deep"],
  ["0x7727ea51af0441c20da14dcd68a15dac8c9ebd589c5be8fa8c87c1d3720450bc", "semente de fuzz padrao do Hardhat"],
  ["0x9b779b17422d0df92223018b32b4d1fa46e071723d6817e2486d003becc55f00", "slot ERC-7201 do ReentrancyGuard (OZ 5)"],
  ["0x9f6b58029566fa1e4c23a2c8d7684a440d1662ef0b8322bc08a49ed329e79783", "topico de evento usado na cena de liquidacao"],
]);
const publicConstantFiles = new Set([
  "contracts/hardhat.config.ts",
  "docs/verificacao-formal.md",
  "verification/certora/SecondaryMarket.spec",
  "verification/certora/SettlementScene.spec",
  "scripts/check-secrets.mjs",
]);

function publishedHash(file, line, value) {
  if (publicConstantFiles.has(file) && publicConstants.has(value.toLowerCase())) return true;
  if (file === "contracts/test/Reserve.t.sol" && value === curveOrder &&
      line.trim() === `uint256 internal constant SECP256K1_N = ${curveOrder};`) return true;
  // Entrada do compilador: só vale hex dentro do texto-fonte compilado (bibliotecas e projeto).
  if (/^contracts\/ignition\/deployments\/chain-11155111\/build-info\/[^/]+\.json$/.test(file)) {
    return buildInfoSourceValues(file).has(value);
  }
  if (!/^0x[0-9a-f]{64}$/.test(value)) return false;
  if (file === "docs/reviews/build-infra.md") {
    return new RegExp(`^Envio \\| etapa=(?:Credencial|Emissão|success|failure) tx=${value}$`).test(line);
  }
  if (/^contracts\/deployments\/sepolia-(?:evidencias|demo-mercado|oferta-aberta)\.json$/.test(file)) {
    return line.trim() === `"hash": "${value}",` ||
      line.trim() === `"explorer": "https://sepolia.etherscan.io/tx/${value}"` ||
      line.trim() === `"explorer": "https://sepolia.etherscan.io/tx/${value}",`;
  }
  // Documentação e recibos citados no Escritório: só links do Etherscan para transações já registradas nas evidências Sepolia.
  if (file === "README.md" || file === "docs/task-matrix.md" || file === "apps/web/src/components/office.tsx") {
    return line.includes(`https://sepolia.etherscan.io/tx/${value}`) && recordedSepoliaHashes().has(value);
  }
  // Codehash de cada contrato no manifesto do deployment.
  if (file === "contracts/deployments/sepolia-manifest.json") {
    return new RegExp(`^"(?:identity|share|brl|eur|usd|gbp|oracle|market)": "${value}",?$`).test(line.trim());
  }
  // Registro do Ignition: hashes de transação e bloco, tópicos e dados de eventos e argumentos
  // de chamada (identificadores de papel). Valores fora desses campos continuam suspeitos.
  if (/^contracts\/ignition\/deployments\/chain-11155111\/journal\.jsonl$/.test(file)) {
    return ignitionJournalValues(line).has(value);
  }
  return false;
}

function hexValues(text, into) {
  for (const [value] of text.matchAll(hex64)) into.add(value);
}

function ignitionJournalValues(line) {
  const values = new Set();
  let entry;
  try { entry = JSON.parse(line); } catch { return values; }
  for (const text of [entry.hash, entry.transaction?.hash, entry.receipt?.blockHash]) {
    if (typeof text === "string") hexValues(text, values);
  }
  for (const log of entry.receipt?.logs ?? []) {
    for (const topic of log.topics ?? []) if (typeof topic === "string") hexValues(topic, values);
    if (typeof log.data === "string") hexValues(log.data, values);
  }
  for (const arg of Array.isArray(entry.args) ? entry.args : []) if (typeof arg === "string") hexValues(arg, values);
  return values;
}

let sepoliaHashes;
function recordedSepoliaHashes() {
  if (!sepoliaHashes) {
    sepoliaHashes = new Set();
    for (const file of ["contracts/deployments/sepolia-evidencias.json", "contracts/deployments/sepolia-demo-mercado.json",
      "contracts/deployments/sepolia-oferta-aberta.json"]) {
      try {
        const text = readFileSync(join(root, file), "utf8");
        for (const [, value] of text.matchAll(/"hash": "(0x[0-9a-f]{64})"/g)) sepoliaHashes.add(value);
      } catch { /* sem evidência: nenhum link liberado */ }
    }
  }
  return sepoliaHashes;
}

const buildInfoCache = new Map();
function buildInfoSourceValues(file) {
  if (!buildInfoCache.has(file)) {
    const values = new Set();
    try {
      const sources = JSON.parse(readFileSync(join(root, file), "utf8")).input?.sources ?? {};
      for (const source of Object.values(sources)) {
        if (typeof source?.content === "string") hexValues(source.content, values);
      }
    } catch { /* arquivo ilegível: nada liberado */ }
    buildInfoCache.set(file, values);
  }
  return buildInfoCache.get(file);
}

let scanned = 0;
let hits = 0;
for (const file of files) {
  const path = join(root, file);
  const stat = lstatSync(path, { throwIfNoEntry: false });
  if (!stat?.isFile()) continue;
  const bytes = readFileSync(path);
  const utf16 = bytes[0] === 0xff && bytes[1] === 0xfe;
  if (!utf16 && bytes.includes(0)) continue;
  scanned++;

  for (const [index, line] of bytes.toString(utf16 ? "utf16le" : "utf8").split(/\r?\n/).entries()) {
    const findings = rules.filter(([, pattern]) => pattern.test(line)).map(([name]) => name);
    if ([...line.matchAll(hex64)].some(([value]) => !publishedHash(file, line, value))) {
      findings.push("hex de 64 caracteres");
    }
    if (findings.length === 0) continue;
    hits++;
    console.error(`${JSON.stringify(file)}:${index + 1}: ${findings.join(", ")}`);
  }
}

console.log(`Varredura local: ${scanned} arquivos de texto, ${hits} linhas suspeitas.`);
if (hits > 0) process.exitCode = 1;
