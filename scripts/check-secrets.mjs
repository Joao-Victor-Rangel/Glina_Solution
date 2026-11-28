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

function publishedHash(file, line, value) {
  if (file === "contracts/test/Reserve.t.sol" && value === curveOrder &&
      line.trim() === `uint256 internal constant SECP256K1_N = ${curveOrder};`) return true;
  if (!/^0x[0-9a-f]{64}$/.test(value)) return false;
  if (file === "docs/reviews/build-infra.md") {
    return new RegExp(`^Envio \\| etapa=(?:Credencial|Emissão|success|failure) tx=${value}$`).test(line);
  }
  return file === "contracts/deployments/sepolia-evidencias.json" &&
    (line.trim() === `"hash": "${value}",` ||
     line.trim() === `"explorer": "https://sepolia.etherscan.io/tx/${value}"`);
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
