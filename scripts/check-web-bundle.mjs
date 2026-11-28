#!/usr/bin/env node
// Varre a saida de build do Next (apps/web/.next) em busca de segredos que nao
// podem chegar ao navegador: hex com cara de chave privada, chaves de API e URLs
// de RPC com chave embutida.
//
// Uso:
//   node scripts/check-web-bundle.mjs [diretorio-.next] [--canary=VALOR ...] [--self-test]
//
// Sem argumento, usa apps/web/.next a partir da raiz do repositorio. Os diretorios
// cache/ e dev/ sao ignorados (nao entram no deploy de producao).
//
// Hex de 64 caracteres: a build de producao contem centenas de constantes publicas
// das bibliotecas de criptografia (curvas, hash-to-curve, topicos de eventos). Um
// valor so e aceito quando tambem aparece no codigo-fonte versionado (src/) ou nas
// dependencias criptograficas instaladas (node_modules/@noble, @scure, viem, ox,
// abitype) ao lado da build; ou seja, nao veio de configuracao nem de ambiente.
// Tambem sao ignorados, pela estrutura exata do JSON, dois valores gerados pelo
// proprio Next em arquivos so de servidor: as chaves de preview de cada build
// (preview-props.json, prerender-manifest.json) e o hash de conteudo em
// routeCache.key dos arquivos .meta de paginas pre-renderizadas.
//
// Valores de --canary (ou da variavel GLINA_BUNDLE_CANARIES, separados por
// virgula) nao podem aparecer em nenhum arquivo; use-os para provar que uma
// variavel de servidor nao vazou para a build. Achados sao impressos abreviados.
// Saida 0 sem achados, 1 com achados e 2 quando a build ou as dependencias faltam.

import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const TEXT_EXTENSIONS = new Set([
  ".js", ".mjs", ".cjs", ".css", ".html", ".json", ".rsc", ".body", ".meta", ".map", ".txt", ".md", ".svg",
]);
const SKIPPED_DIRS = new Set(["cache", "dev"]);
const PROVENANCE_DIRS = ["src", "node_modules/@noble", "node_modules/@scure", "node_modules/viem", "node_modules/ox",
  "node_modules/abitype"];
const PROVENANCE_EXTENSIONS = /\.(?:[cm]?js|tsx?|json)$/;
const NEXT_PREVIEW_FILES = new Set(["server/preview-props.json", "prerender-manifest.json"]);

// Partes publicas que o navegador recebe: assets estaticos e respostas pre-renderizadas.
function isPublic(rel) {
  const p = rel.split(sep).join("/");
  return p.startsWith("static/") ||
    (p.startsWith("server/app/") && /\.(html|rsc|body|segments)$/.test(p)) ||
    (p.startsWith("server/pages/") && /\.html$/.test(p));
}

const rules = [
  ["chave OpenAI", /\bsk-(?:(?:proj|svcacct|admin)-)?[A-Za-z0-9_-]{20,}/g],
  ["chave Anthropic", /\bsk-ant-[A-Za-z0-9_-]{20,}/g],
  ["token GitHub", /\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,})\b/g],
  ["chave AWS", /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/g],
  ["chave Google", /\bAIza[0-9A-Za-z_-]{35}\b/g],
  ["chave Stripe", /\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b/g],
  ["token Slack", /\bxox[abposr]-[A-Za-z0-9-]{10,}/g],
  ["token Vercel/Railway", /\b(?:VERCEL|RAILWAY)_(?:TOKEN|API_TOKEN)\b\s*[:=]\s*["'`][A-Za-z0-9_-]{16,}/g],
  ["chave privada PEM", /-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----/g],
  ["URL de banco com senha", /\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis):\/\/[^:\s/@"'`]+:[^\s/@"'`]+@/gi],
  ["RPC Alchemy com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*alchemy\.com\/v2\/[A-Za-z0-9_-]{8,}/gi],
  ["RPC Infura com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*infura\.io\/(?:ws\/)?v3\/[0-9a-f]{32}/gi],
  ["RPC QuickNode com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]+\.quiknode\.pro\/[A-Za-z0-9]{16,}/gi],
  ["RPC Ankr com chave", /\b(?:https?|wss?):\/\/rpc\.ankr\.com\/[a-z0-9_]+\/[0-9a-f]{32,}/gi],
  ["RPC Chainstack/Blast com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]+\.(?:p2pify\.com|blastapi\.io)\/[0-9a-f-]{32,}/gi],
  ["RPC Tenderly com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*\.gateway\.tenderly\.co\/[A-Za-z0-9]{16,}/gi],
  ["URL com chave na consulta",
    /\b(?:https?|wss?):\/\/[^\s"'`<>]+[?&](?:api[-_]?key|apikey|key|token|access[-_]?token|secret|dkey)=[A-Za-z0-9_-]{16,}/gi],
  ["atribuicao de credencial",
    /\b[A-Z0-9_]*(?:PRIVATE_KEY|SECRET_KEY|API_KEY|ACCESS_KEY|AUTH_TOKEN)\b["']?\s*[:=]\s*["'`](?:0x)?[A-Za-z0-9_+/-]{16,}["'`]/g],
];
const hex64 = /(?<![0-9a-fA-F])(?:0x)?[0-9a-fA-F]{64}(?![0-9a-fA-F])/g;

// Conjunto de hex de 64 caracteres presentes no fonte versionado e nas dependencias criptograficas.
export function provenanceHex(webRoot) {
  const known = new Set();
  let files = 0;
  for (const sub of PROVENANCE_DIRS) {
    const dir = join(webRoot, sub);
    if (!statSync(dir, { throwIfNoEntry: false })?.isDirectory()) continue;
    for (const file of walk(dir)) {
      if (!PROVENANCE_EXTENSIONS.test(file)) continue;
      files++;
      for (const [value] of readFileSync(file, "utf8").matchAll(hex64)) known.add(value.replace(/^0x/, "").toLowerCase());
    }
  }
  return { known, files };
}

// Valores gerados pelo Next em arquivos so de servidor: chaves de preview da build e
// hash de conteudo do cache de rota. Somente os campos exatos sao aceitos.
function nextGeneratedHex(rel, text) {
  const isMeta = rel.startsWith("server/") && rel.endsWith(".meta");
  if (!NEXT_PREVIEW_FILES.has(rel) && !isMeta) return { values: new Set(), kind: undefined };
  let json;
  try { json = JSON.parse(text); } catch { return { values: new Set(), kind: undefined }; }
  if (isMeta) {
    const match = /^\/route-cache\/[A-Z_]+\/([0-9a-f]{64})\//.exec(json?.routeCache?.key ?? "");
    return { values: new Set(match ? [match[1]] : []), kind: "routeCache" };
  }
  const preview = json.preview ?? json;
  return {
    values: new Set(["previewModeId", "previewModeSigningKey", "previewModeEncryptionKey"]
      .map((key) => preview?.[key]).filter((v) => typeof v === "string").map((v) => v.toLowerCase())),
    kind: "preview",
  };
}

// Repeticoes triviais (zeros, f's, padroes curtos) nao tem entropia de chave.
function lowEntropy(hex) {
  return new Set(hex).size <= 4 || /^(.{1,8})\1+$/.test(hex);
}

function redact(value) {
  return value.length <= 14 ? `${value.slice(0, 4)}...` : `${value.slice(0, 10)}...${value.slice(-4)} (${value.length} car.)`;
}

function walk(dir, skipTopLevel = new Set(), base = dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (dir === base && skipTopLevel.has(entry.name)) continue;
      walk(full, skipTopLevel, base, out);
    } else if (entry.isFile()) {
      out.push(full);
    }
  }
  return out;
}

export function scan(dir, { canaries = [], knownHex = new Set() } = {}) {
  const findings = [];
  const stats = { files: 0, publicFiles: 0, bytes: 0, dependencyHex: new Set(), previewKeys: 0, routeCacheKeys: 0 };
  for (const file of walk(dir, SKIPPED_DIRS)) {
    const rel = relative(dir, file);
    const ext = rel.slice(rel.lastIndexOf("."));
    if (!TEXT_EXTENSIONS.has(ext) && rel.includes(".")) continue;
    const bytes = readFileSync(file);
    if (bytes.includes(0)) continue;
    const text = bytes.toString("utf8");
    const pub = isPublic(rel);
    stats.files++;
    stats.bytes += bytes.length;
    if (pub) stats.publicFiles++;
    const relPosix = rel.split(sep).join("/");
    const where = `${relPosix}${pub ? " [publico]" : ""}`;
    const generated = nextGeneratedHex(relPosix, text);

    for (const [name, pattern] of rules) {
      for (const match of text.matchAll(pattern)) findings.push({ where, rule: name, value: redact(match[0]) });
    }
    for (const match of text.matchAll(hex64)) {
      const hex = match[0].replace(/^0x/, "").toLowerCase();
      if (knownHex.has(hex)) { stats.dependencyHex.add(hex); continue; }
      if (generated.values.has(hex)) {
        if (generated.kind === "preview") stats.previewKeys++; else stats.routeCacheKeys++;
        continue;
      }
      if (lowEntropy(hex)) continue;
      findings.push({ where, rule: "hex de 64 caracteres (formato de chave privada)", value: redact(match[0]) });
    }
    for (const canary of canaries) {
      if (text.includes(canary)) findings.push({ where, rule: "valor canario encontrado", value: redact(canary) });
    }
  }
  return { findings, stats };
}

function selfTest() {
  const dir = mkdtempSync(join(tmpdir(), "glina-bundle-selftest-"));
  try {
    const hexKey = "0x" + "4c0883a69102937d6231471b5dbb6204" + "fe5129617082792ae468d01a3f362318";
    const libConstant = "7ae96a2b657c07106e64479eac3434e9" + "9cf0497512f58995c1396c28719501ee";
    const previewKey = "5d1c".repeat(2) + "9a7b3e60".repeat(7);
    const web = join(dir, "web");
    mkdirSync(join(web, "node_modules", "@noble", "curves"), { recursive: true });
    writeFileSync(join(web, "node_modules", "@noble", "curves", "k.js"), `const c = BigInt('0x${libConstant.toUpperCase()}');`);
    const planted = {
      "static/chunks/a.js": `const k="${hexKey}";`,
      "static/chunks/b.js": `fetch("https://eth-sepolia.g.alchemy.com/v2/" ); const u="https://eth-sepolia.g.alchemy.com/v2/${"Ab3dE".repeat(4)}";`,
      "static/chunks/c.js": `const o="${"sk-" + "proj-" + "x1Y2z3".repeat(5)}";`,
      "server/app/index.html": `<a href="https://sepolia.infura.io/v3/${"0a1b2c3d".repeat(4)}">`,
      "server/app/x.rsc": `"https://api.example.invalid/rpc?apikey=${"Q7w8E9r0".repeat(3)}"`,
      "static/chunks/d.js": `{SEPOLIA_PRIVATE_KEY:"${"9f8e7d6c5b4a".repeat(2)}"}`,
      "static/chunks/e.js": `canario-${"t2".repeat(8)}`,
      "server/app/vazou.html": `<p>${previewKey}</p>`,
      "cache/ignorado.js": `const k="${hexKey}";`,
      "dev/ignorado.js": `const k="${hexKey}";`,
    };
    const clean = {
      "static/chunks/ok.js": [
        `0x${libConstant}`, "0x" + "0".repeat(64), "0x" + "ab".repeat(32), "https://eth-sepolia.g.alchemy.com/v2/",
        "https://sepolia.etherscan.io/tx/0x12",
      ].join(";"),
      "server/preview-props.json": JSON.stringify({ previewModeId: previewKey }),
      "server/app/index.meta": JSON.stringify({ routeCache: { key: `/route-cache/APP_PAGE/${previewKey}/$/index` } }),
    };
    planted["server/app/outra.meta"] = JSON.stringify({ headers: { x: previewKey } });
    const next = join(web, ".next");
    for (const [rel, content] of Object.entries({ ...planted, ...clean })) {
      mkdirSync(dirname(join(next, rel)), { recursive: true });
      writeFileSync(join(next, rel), content);
    }
    const { known } = provenanceHex(web);
    const { findings } = scan(next, { canaries: [`canario-${"t2".repeat(8)}`], knownHex: known });
    const byFile = (rel) => findings.filter((f) => f.where.startsWith(rel)).map((f) => f.rule);
    const expectations = [
      ["static/chunks/a.js", "hex de 64 caracteres (formato de chave privada)"],
      ["static/chunks/b.js", "RPC Alchemy com chave"],
      ["static/chunks/c.js", "chave OpenAI"],
      ["server/app/index.html", "RPC Infura com chave"],
      ["server/app/x.rsc", "URL com chave na consulta"],
      ["static/chunks/d.js", "atribuicao de credencial"],
      ["static/chunks/e.js", "valor canario encontrado"],
      ["server/app/vazou.html", "hex de 64 caracteres (formato de chave privada)"],
      ["server/app/outra.meta", "hex de 64 caracteres (formato de chave privada)"],
    ];
    const problems = [];
    for (const [rel, rule] of expectations) if (!byFile(rel).includes(rule)) problems.push(`nao detectou ${rule} em ${rel}`);
    if (byFile("static/chunks/b.js").length !== 1) problems.push("b.js: a URL sem chave nao deveria ser achado");
    if (byFile("cache/").length || byFile("dev/").length) problems.push("cache/ e dev/ deveriam ser ignorados");
    if (byFile("static/chunks/ok.js").length) problems.push(`falso positivo em ok.js: ${byFile("static/chunks/ok.js")}`);
    if (byFile("server/preview-props.json").length) problems.push("chave de preview do Next deveria ser ignorada");
    if (byFile("server/app/index.meta").length) problems.push("routeCache.key do Next deveria ser ignorado");
    if (findings.some((f) => f.value.includes(hexKey))) problems.push("valor impresso sem abreviar");
    if (problems.length) {
      for (const p of problems) console.error(`FALHA autoteste: ${p}`);
      return 1;
    }
    console.log(`Autoteste: ${expectations.length} achados plantados detectados, 0 falsos positivos nos controles.`);
    return 0;
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

const args = process.argv.slice(2);
if (args.includes("--self-test")) process.exit(selfTest());

const canaries = [
  ...args.filter((a) => a.startsWith("--canary=")).map((a) => a.slice("--canary=".length)),
  ...(process.env.GLINA_BUNDLE_CANARIES ?? "").split(","),
].map((c) => c.trim()).filter(Boolean);
if (canaries.some((c) => c.length < 12)) {
  console.error("Cada canario precisa de pelo menos 12 caracteres para evitar coincidencias.");
  process.exit(2);
}
const positional = args.filter((a) => !a.startsWith("--"));
const target = resolve(positional[0] ?? join(repoRoot, "apps", "web", ".next"));
if (!statSync(target, { throwIfNoEntry: false })?.isDirectory() ||
    !statSync(join(target, "static"), { throwIfNoEntry: false })?.isDirectory()) {
  console.error(`Build do Next nao encontrada em ${target}. Rode npm run build em apps/web antes.`);
  process.exit(2);
}

const webRoot = dirname(target);
const provenance = provenanceHex(webRoot);
if (!statSync(join(webRoot, "node_modules", "viem"), { throwIfNoEntry: false })?.isDirectory()) {
  console.error(`Dependencias nao encontradas em ${join(webRoot, "node_modules")}. Rode npm ci em apps/web antes.`);
  process.exit(2);
}

const { findings, stats } = scan(target, { canaries, knownHex: provenance.known });
for (const f of findings) console.error(`${f.where}: ${f.rule}: ${f.value}`);
console.log(`Varredura da build: ${stats.files} arquivos de texto (${stats.publicFiles} publicos), ` +
  `${(stats.bytes / 1048576).toFixed(1)} MiB, ${canaries.length} canarios, ${findings.length} achados.`);
console.log(`Hex de 64 caracteres aceitos por procedencia: ${stats.dependencyHex.size} valores distintos ` +
  `encontrados em ${provenance.files} arquivos de src/ e dependencias criptograficas; ` +
  `${stats.previewKeys} chaves de preview e ${stats.routeCacheKeys} hashes routeCache gerados pelo Next ignorados.`);
if (findings.length) process.exitCode = 1;
