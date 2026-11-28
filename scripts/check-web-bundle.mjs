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
// Hex de 64 caracteres: exceto valores publicos aprovados individualmente, e
// ocorrencias nos campos de preview e routeCache gerados pelo Next no servidor.
// Arquivos locais de codigo e dependencias instaladas nao geram excecoes.
//
// Valores de --canary (ou da variavel GLINA_BUNDLE_CANARIES, separados por
// virgula) nao podem aparecer em nenhum arquivo; use-os para provar que uma
// variavel de servidor nao vazou para a build. Os valores nao sao impressos.
// Saida 0 sem achados, 1 com achados e 2 quando falta a build ou o uso e invalido.

import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync, mkdirSync } from "node:fs";
import { createHash, randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { dirname, extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { approvedHex } from "./web-bundle-public-hex.mjs";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");

const TEXT_EXTENSIONS = new Set([
  ".js", ".mjs", ".cjs", ".css", ".html", ".json", ".rsc", ".body", ".meta", ".map", ".txt", ".md", ".svg",
]);
const SKIPPED_DIRS = new Set(["cache", "dev"]);
const NEXT_PREVIEW_FILES = new Set(["server/preview-props.json", "prerender-manifest.json"]);
const PREVIEW_KEYS = ["previewModeSigningKey", "previewModeEncryptionKey"];

// Partes publicas que o navegador recebe: assets estaticos e respostas pre-renderizadas.
function isPublic(rel) {
  return rel.startsWith("static/") ||
    (rel.startsWith("server/app/") && /\.(html|rsc|body|segments)$/.test(rel)) ||
    (rel.startsWith("server/pages/") && /\.html$/.test(rel));
}

const rules = [
  ["chave Anthropic", /\bsk-ant-[A-Za-z0-9_-]{20,}/g],
  ["chave OpenAI", /\bsk-(?!ant-)(?:(?:proj|svcacct|admin)-)?[A-Za-z0-9_-]{20,}/g],
  ["token GitHub", /\b(?:gh[pousr]_[A-Za-z0-9_]{30,}|github_pat_[A-Za-z0-9_]{30,})\b/g],
  ["chave AWS", /\b(?:AKIA|ASIA)[A-Z0-9]{16}\b/g],
  ["chave Google", /\bAIza[0-9A-Za-z_-]{35}\b/g],
  ["chave Stripe", /\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b/g],
  ["chave Etherscan", /(?<![A-Za-z0-9_-])[A-Z0-9]{34}(?![A-Za-z0-9_-])/g],
  ["token npm", /\bnpm_[A-Za-z0-9]{36,}\b/g],
  ["token Slack", /\bxox[abposr]-[A-Za-z0-9-]{10,}/g],
  ["token Vercel/Railway", /\b(?:VERCEL|RAILWAY)_(?:TOKEN|API_TOKEN)\b["']?\s*[:=]\s*["'`][A-Za-z0-9_-]{16,}/gi],
  ["chave privada PEM", /-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----/g],
  ["URL de banco com senha", /\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis):\/\/[^:\s/@"'`]+:[^\s/@"'`]+@/gi],
  ["RPC Alchemy com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*alchemy\.com\/v2\/[A-Za-z0-9_-]{8,}/gi],
  ["RPC Infura com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*infura\.io\/(?:ws\/)?v3\/[0-9a-f]{32}/gi],
  ["RPC QuickNode com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]+\.quiknode\.pro\/[A-Za-z0-9]{16,}/gi],
  ["RPC Ankr com chave", /\b(?:https?|wss?):\/\/rpc\.ankr\.com\/[a-z0-9_]+\/[0-9a-f]{32,}/gi],
  ["RPC Chainstack/Blast com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]+\.(?:p2pify\.com|blastapi\.io)\/[0-9a-f-]{32,}/gi],
  ["RPC Tenderly com chave", /\b(?:https?|wss?):\/\/[a-z0-9.-]*\.gateway\.tenderly\.co\/[A-Za-z0-9]{16,}/gi],
  ["RPC GetBlock com chave", /\b(?:https?|wss?):\/\/go\.getblock\.io\/[A-Za-z0-9_-]{16,}/gi],
  ["RPC dRPC com chave no caminho", /\b(?:https?|wss?):\/\/[a-z0-9.-]+\.drpc\.org\/[a-z0-9_-]+\/[A-Za-z0-9_-]{16,}/gi],
  ["URL HTTP/RPC com credencial",
    /\b(?:https?|wss?):\/\/[^\s/@"'`<>]+@(?:[a-z0-9-]+(?:\.[a-z0-9-]+)+|\[[0-9a-f:]+\])/gi],
  ["URL com chave na consulta",
    /\b(?:https?|wss?):\/\/[^\s"'`<>]+[?&](?:api[-_]?key|key|token|access[-_]?token|secret|dkey)=[A-Za-z0-9_%+/-]{8,}/gi],
  ["atribuicao de credencial",
    /\b[A-Z0-9_]*(?:PRIVATE_KEY|SECRET_KEY|API_KEY|ACCESS_KEY|AUTH_TOKEN)\b["']?\s*[:=]\s*["'`](?:0x)?[A-Za-z0-9_+/-]{16,}["'`]/g],
];
const hex64 = /(?<![0-9a-fA-F])(?:0x)?[0-9a-fA-F]{64}(?![0-9a-fA-F])/g;

// Mascara apenas os campos esperados, somente para a heuristica de hex.
// Exigir round-trip sem espacos de formatacao evita perder campos duplicados,
// escapes ou qualquer outro trecho de texto durante a serializacao.
function maskNextFields(rel, text, stats) {
  const isMeta = rel.startsWith("server/app/") && rel.endsWith(".meta");
  if (!NEXT_PREVIEW_FILES.has(rel) && !isMeta) return text;
  let json;
  try { json = JSON.parse(text); } catch { return text; }
  const compact = text.replace(/"(?:\\[\s\S]|[^"\\])*"|\s+/g, (token) => token.startsWith('"') ? token : "");
  if (JSON.stringify(json) !== compact) return text;
  if (isMeta) {
    const key = json?.routeCache?.key;
    const match = typeof key === "string" && /^\/route-cache\/APP_(?:PAGE|ROUTE)\/([0-9a-f]{64})\/\$\/(.+)$/.exec(key);
    if (!match || match[2] !== rel.slice("server/app/".length, -".meta".length)) return text;
    json.routeCache.key = key.replace(match[1], "[hash]");
    stats.routeCacheKeys++;
  } else {
    const preview = rel === "prerender-manifest.json" ? json?.preview : json;
    for (const key of PREVIEW_KEYS) {
      if (typeof preview?.[key] !== "string" || !/^[0-9a-f]{64}$/.test(preview[key])) continue;
      preview[key] = "[preview]";
      stats.previewKeys++;
    }
  }
  return JSON.stringify(json);
}

function* walk(dir, base = dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (dir === base && SKIPPED_DIRS.has(entry.name)) continue;
      yield* walk(full, base);
    } else {
      yield { full, regular: entry.isFile() };
    }
  }
}

function scan(dir, canaries) {
  const findings = [];
  const markers = canaries.map((value) => Buffer.from(value));
  const stats = { allFiles: 0, files: 0, publicFiles: 0, bytes: 0, publicHex: new Set(), previewKeys: 0, routeCacheKeys: 0 };
  for (const { full, regular } of walk(dir)) {
    const rel = relative(dir, full).split(sep).join("/");
    const pub = isPublic(rel);
    const where = `${rel}${pub ? " [publico]" : ""}`;
    if (!regular) {
      findings.push({ where, rule: "entrada nao regular no artefato" });
      continue;
    }
    stats.allFiles++;
    const extension = extname(full);
    const textCandidate = !extension || TEXT_EXTENSIONS.has(extension);
    if (!textCandidate && markers.length === 0) continue;
    const bytes = readFileSync(full);
    for (const marker of markers) {
      if (bytes.includes(marker)) findings.push({ where, rule: "valor canario encontrado" });
    }
    if (!textCandidate) continue;
    if (bytes.includes(0)) continue;
    const text = bytes.toString("utf8");
    stats.files++;
    stats.bytes += bytes.length;
    if (pub) stats.publicFiles++;

    for (const [name, pattern] of rules) {
      for (const _ of text.matchAll(pattern)) findings.push({ where, rule: name });
    }
    for (const match of maskNextFields(rel, text, stats).matchAll(hex64)) {
      const hex = match[0].replace(/^0x/, "").toLowerCase();
      const fingerprint = createHash("sha256").update(hex).digest("base64");
      if (approvedHex.has(fingerprint)) { stats.publicHex.add(fingerprint); continue; }
      findings.push({ where, rule: "hex de 64 caracteres (formato de chave privada)" });
    }
  }
  return { findings, stats };
}

function selfTest() {
  const temp = resolve(tmpdir(), "codex-fix-t2");
  mkdirSync(temp, { recursive: true });
  const dir = mkdtempSync(join(temp, "bundle-selftest-"));
  try {
    const hexKey = "0x" + randomBytes(32).toString("hex");
    const libConstant = "0".repeat(64);
    const previewKey = randomBytes(32).toString("hex");
    const unknown = [...randomBytes(64)].map((byte) => "1234"[byte % 4]).join("");
    const canary = randomBytes(24).toString("base64url");
    const opaque = (size = 24) => randomBytes(size).toString("base64url");
    const alphanumeric = (size) => [...randomBytes(size)]
      .map((byte) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"[byte % 36]).join("");
    const web = join(dir, "web");
    mkdirSync(join(web, "node_modules", "@noble", "curves"), { recursive: true });
    writeFileSync(join(web, "node_modules", "@noble", "curves", "k.js"), `const c = BigInt('0x${unknown}');`);
    mkdirSync(join(web, "src"));
    writeFileSync(join(web, "src", "generated.ts"), `const k = "${hexKey}";`);
    const planted = {
      "static/chunks/a.js": `const k="${hexKey}";`,
      "static/chunks/b.js": `fetch("https://eth-sepolia.g.alchemy.com/v2/" ); const u="https://eth-sepolia.g.alchemy.com/v2/${opaque()}";`,
      "static/chunks/c.js": `const o="sk-proj-${opaque()}";`,
      "server/app/index.html": `<a href="https://sepolia.infura.io/v3/${randomBytes(16).toString("hex")}">`,
      "server/app/x.rsc": `"https://api.example.invalid/rpc?apikey=${opaque()}"`,
      "static/chunks/d.js": `{SEPOLIA_PRIVATE_KEY:"${opaque()}"}`,
      "static/chunks/e.js": canary,
      "static/media/marker.bin": Buffer.concat([Buffer.of(0, 255), Buffer.from(canary)]),
      "server/app/nul.js": Buffer.concat([Buffer.of(0), Buffer.from(canary)]),
      "static/chunks/etherscan.js": JSON.stringify(alphanumeric(34)),
      "static/chunks/npm.js": JSON.stringify("npm_" + alphanumeric(36)),
      "static/chunks/stripe.js": JSON.stringify("sk_test_" + alphanumeric(24)),
      "static/chunks/drpc.js": `"https://lb.drpc.org/ogrpc?network=sepolia&dkey=${opaque()}"`,
      "static/chunks/drpc-path.js": `"wss://lb.drpc.org/sepolia/${opaque()}"`,
      "static/chunks/getblock.js": `"https://go.getblock.io/${opaque()}/"`,
      "static/chunks/basic.js": `"https://rpc:${opaque()}@exemplo.invalid"`,
      "static/chunks/opaque.js": JSON.stringify(unknown),
      "static/chunks/repetido.js": JSON.stringify(("a" + randomBytes(2).toString("hex").slice(1)).repeat(16)),
      "static/cache/desconhecido.bin": canary,
      "server/app/vazou.html": `<p>${previewKey}</p>`,
      "cache/ignorado.js": `const k="${hexKey}";` + canary,
      "dev/ignorado.js": `const k="${hexKey}";` + canary,
      "prerender-manifest.json": JSON.stringify({ preview: { previewModeSigningKey: previewKey }, outro: previewKey }),
      "server/app/repetido.meta": JSON.stringify({ routeCache: { key: `/route-cache/APP_PAGE/${previewKey}/$/repetido` },
        outro: previewKey }),
      "server/app/duplicado.meta": `{"outro":"${previewKey}","outro":null,"routeCache":{"key":"/route-cache/APP_PAGE/${previewKey}/$/duplicado"}}`,
    };
    const clean = {
      "static/chunks/ok.js": [
        `0x${libConstant}`, "https://eth-sepolia.g.alchemy.com/v2/", "https://lb.drpc.org/ogrpc?network=sepolia",
        "https://sepolia.etherscan.io/tx/0x12", "https://user:pass@host", "https://a@b",
      ].join(";"),
      "server/preview-props.json": JSON.stringify({ previewModeSigningKey: previewKey }, null, 2),
      "server/app/index.meta": JSON.stringify({ routeCache: { key: `/route-cache/APP_PAGE/${previewKey}/$/index` } }, null, 2),
    };
    planted["server/app/outra.meta"] = JSON.stringify({ headers: { x: previewKey } });
    const next = join(web, ".next");
    for (const [rel, content] of Object.entries({ ...planted, ...clean })) {
      mkdirSync(dirname(join(next, rel)), { recursive: true });
      writeFileSync(join(next, rel), content);
    }
    const { findings } = scan(next, [canary]);
    const byFile = (rel) => findings.filter((f) => f.where.split(" [publico]")[0] === rel).map((f) => f.rule);
    const expectations = [
      ["static/chunks/a.js", "hex de 64 caracteres (formato de chave privada)"],
      ["static/chunks/b.js", "RPC Alchemy com chave"],
      ["static/chunks/c.js", "chave OpenAI"],
      ["server/app/index.html", "RPC Infura com chave"],
      ["server/app/x.rsc", "URL com chave na consulta"],
      ["static/chunks/d.js", "atribuicao de credencial"],
      ["static/chunks/e.js", "valor canario encontrado"],
      ["static/media/marker.bin", "valor canario encontrado"],
      ["server/app/nul.js", "valor canario encontrado"],
      ["static/cache/desconhecido.bin", "valor canario encontrado"],
      ["static/chunks/etherscan.js", "chave Etherscan"],
      ["static/chunks/npm.js", "token npm"],
      ["static/chunks/stripe.js", "chave Stripe"],
      ["static/chunks/drpc.js", "URL com chave na consulta"],
      ["static/chunks/drpc-path.js", "RPC dRPC com chave no caminho"],
      ["static/chunks/getblock.js", "RPC GetBlock com chave"],
      ["static/chunks/basic.js", "URL HTTP/RPC com credencial"],
      ["static/chunks/opaque.js", "hex de 64 caracteres (formato de chave privada)"],
      ["static/chunks/repetido.js", "hex de 64 caracteres (formato de chave privada)"],
      ["server/app/vazou.html", "hex de 64 caracteres (formato de chave privada)"],
      ["server/app/outra.meta", "hex de 64 caracteres (formato de chave privada)"],
      ["prerender-manifest.json", "hex de 64 caracteres (formato de chave privada)"],
      ["server/app/repetido.meta", "hex de 64 caracteres (formato de chave privada)"],
      ["server/app/duplicado.meta", "hex de 64 caracteres (formato de chave privada)"],
    ];
    const problems = [];
    for (const [rel, rule] of expectations) if (!byFile(rel).includes(rule)) problems.push(`nao detectou ${rule} em ${rel}`);
    if (byFile("static/chunks/b.js").length !== 1) problems.push("b.js: a URL sem chave nao deveria ser achado");
    if (findings.some((f) => /^(cache|dev)\//.test(f.where))) problems.push("cache/ e dev/ deveriam ser ignorados");
    if (byFile("static/chunks/ok.js").length) problems.push(`falso positivo em ok.js: ${byFile("static/chunks/ok.js")}`);
    if (byFile("server/preview-props.json").length) problems.push("chave de preview do Next deveria ser ignorada");
    if (byFile("server/app/index.meta").length) problems.push("routeCache.key do Next deveria ser ignorado");
    if (byFile("server/app/repetido.meta").length !== 1 || byFile("prerender-manifest.json").length !== 1 ||
        byFile("server/app/duplicado.meta").length !== 2) problems.push("mascara do Next em ocorrencias incorretas");
    if (!scan(next, [previewKey]).findings.some((f) =>
      f.where === "server/preview-props.json" && f.rule === "valor canario encontrado")) {
      problems.push("canario em um campo de preview nao deveria ser ignorado");
    }
    if (findings.some((f) => Object.hasOwn(f, "value"))) problems.push("achado nao deve incluir o valor");
    if (problems.length) {
      for (const p of problems) console.error(`FALHA autoteste: ${p}`);
      return 1;
    }
    console.log(`Autoteste: ${expectations.length} achados plantados detectados, 0 falsos positivos nos controles.`);
    return 0;
  } finally {
    if (dirname(dir) === temp) rmSync(dir, { recursive: true, force: true });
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

const { findings, stats } = scan(target, canaries);
for (const f of findings) console.error(`${f.where}: ${f.rule}`);
console.log(`Varredura da build: ${stats.files}/${stats.allFiles} arquivos de texto (${stats.publicFiles} publicos), ` +
  `${(stats.bytes / 1048576).toFixed(1)} MiB, ${canaries.length} canarios, ${findings.length} achados.`);
console.log(`Hex de 64 caracteres aceitos: ${stats.publicHex.size} valores publicos distintos; ` +
  `${stats.previewKeys} ocorrencias em campos de preview e ${stats.routeCacheKeys} em routeCache.key.`);
if (findings.length) process.exitCode = 1;
