#!/usr/bin/env node
// Smoke test somente de leitura da API publica do Glina Nexus.
//
// Uso:
//   node scripts/smoke-api.mjs <url-base> [--cors-allowed=<origem>] [--cors-denied=<origem>]
//
// Exemplos:
//   node scripts/smoke-api.mjs http://127.0.0.1:8000
//   node scripts/smoke-api.mjs https://<servico>.up.railway.app --cors-denied=https://exemplo.invalid
//
// Verifica /health, /explain, /quote, /policies/catalogo e respostas 4xx para
// entradas invalidas. Envia apenas consultas sem estado; nao usa credenciais.
// Saida 0 quando todas as verificacoes passam, 1 quando alguma falha e 2 em uso incorreto.

const TIMEOUT_MS = Number(process.env.SMOKE_TIMEOUT_MS ?? 15000);

function usage(message) {
  if (message) console.error(message);
  console.error("Uso: node scripts/smoke-api.mjs <url-base> [--cors-allowed=<origem>] [--cors-denied=<origem>]");
  process.exit(2);
}

function parseOrigin(value, flag) {
  let url;
  try { url = new URL(value); } catch { usage(`${flag} deve ser uma origem HTTP(S).`); }
  if (!["http:", "https:"].includes(url.protocol) || url.pathname !== "/" || url.search || url.hash) {
    usage(`${flag} deve ser uma origem HTTP(S) sem caminho.`);
  }
  return url.origin;
}

const args = process.argv.slice(2);
const positional = args.filter((arg) => !arg.startsWith("--"));
const options = Object.fromEntries(args.filter((arg) => arg.startsWith("--")).map((arg) => {
  const [key, ...rest] = arg.slice(2).split("=");
  return [key, rest.join("=")];
}));
for (const key of Object.keys(options)) {
  if (!["cors-allowed", "cors-denied"].includes(key)) usage(`Opcao desconhecida: --${key}`);
}
if (positional.length !== 1) usage();

let base;
try { base = new URL(positional[0]); } catch { usage("A URL base e invalida."); }
if (!["http:", "https:"].includes(base.protocol)) usage("A URL base deve usar http ou https.");
if (base.username || base.password || base.search || base.hash) {
  usage("A URL base nao pode conter credenciais, consulta ou fragmento.");
}
const baseUrl = base.href.replace(/\/+$/, "");
const corsAllowed = options["cors-allowed"] ? parseOrigin(options["cors-allowed"], "--cors-allowed") : undefined;
const corsDenied = options["cors-denied"] ? parseOrigin(options["cors-denied"], "--cors-denied") : undefined;

async function request(method, path, { json, headers = {} } = {}) {
  const init = { method, headers: { Accept: "application/json", ...headers }, redirect: "manual",
    signal: AbortSignal.timeout(TIMEOUT_MS) };
  if (json !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = typeof json === "string" ? json : JSON.stringify(json);
  }
  const started = performance.now();
  const response = await fetch(`${baseUrl}${path}`, init);
  const text = await response.text();
  let body;
  try { body = text ? JSON.parse(text) : undefined; } catch { body = undefined; }
  return { status: response.status, headers: response.headers, body, ms: Math.round(performance.now() - started) };
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function nonEmptyText(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function assertFailure(res, status, codigo) {
  assert(res.status === status, `esperado HTTP ${status}, recebido ${res.status}`);
  assert(res.body?.detail?.codigo === codigo, `esperado detail.codigo ${codigo}`);
  assert(nonEmptyText(res.body.detail.mensagem), "detail.mensagem ausente");
  return `${res.status} ${codigo}`;
}

function assertExplanation(res, codigo) {
  assert(res.status === 200, `HTTP ${res.status}`);
  assert(res.body?.codigo === codigo, "codigo inesperado");
  for (const field of ["titulo", "explicacao", "acao_sugerida", "quem_resolve", "severidade"]) {
    assert(nonEmptyText(res.body[field]), `campo ${field} ausente`);
  }
}

function assertQuote(res) {
  assert(res.status === 200, `HTTP ${res.status}`);
  const { linhas, resultados, avisos } = res.body ?? {};
  assert(Array.isArray(linhas) && linhas.length > 0, "linhas vazias");
  assert(resultados && typeof resultados === "object" && !Array.isArray(resultados) &&
    Object.keys(resultados).length > 0, "resultados ausentes");
  assert(Array.isArray(avisos), "avisos ausentes");
}

const checks = [
  ["GET /health", async () => {
    const res = await request("GET", "/health");
    assert(res.status === 200, `HTTP ${res.status}`);
    assert(res.body?.status === "ok", "corpo diferente de {\"status\":\"ok\"}");
    return res;
  }],
  ["POST /explain (motivo por nome)", async () => {
    const res = await request("POST", "/explain", { json: { reason: "RECIPIENT_NOT_APPROVED" } });
    assertExplanation(res, "RECIPIENT_NOT_APPROVED");
    return res;
  }],
  ["POST /explain (retorno de revert)", async () => {
    const res = await request("POST", "/explain", { json: { revert_data: "0xe7792495" } });
    assertExplanation(res, "TokenPaused");
    return res;
  }],
  ["POST /quote (exemplo 6.1)", async () => {
    const res = await request("POST", "/quote", { json: { exemplo: true } });
    assertQuote(res);
    return res;
  }],
  ["POST /quote (entrada explicita)", async () => {
    const res = await request("POST", "/quote", { json: {
      Q: 100, x: "6", preco_compra: "6.20", preco_recompra: "5.80", delta: "0.05", P: "5.85", F: "5.85",
    } });
    assertQuote(res);
    return res;
  }],
  ["GET /policies/catalogo", async () => {
    const res = await request("GET", "/policies/catalogo");
    assert(res.status === 200, `HTTP ${res.status}`);
    assert(Array.isArray(res.body?.motivos) && res.body.motivos.length > 0, "motivos vazios");
    assert(Array.isArray(res.body?.erros) && res.body.erros.length > 0, "erros vazios");
    return res;
  }],
  ["POST /explain {} -> 422", async () => {
    const res = await request("POST", "/explain", { json: {} });
    return { ...res, note: assertFailure(res, 422, "ENTRADA_INVALIDA") };
  }],
  ["POST /explain motivo desconhecido -> 422", async () => {
    const res = await request("POST", "/explain", { json: { reason: "NAO_EXISTE" } });
    return { ...res, note: assertFailure(res, 422, "MOTIVO_DESCONHECIDO") };
  }],
  ["POST /quote Q negativo -> 422", async () => {
    const res = await request("POST", "/quote", { json: { Q: -1, x: "6", s_b: "0.01", s_v: "0.01", P: "6", F: "0" } });
    return { ...res, note: assertFailure(res, 422, "ENTRADA_INVALIDA") };
  }],
  ["POST /quote JSON malformado -> 422", async () => {
    const res = await request("POST", "/quote", { json: "{\"exemplo\":" });
    return { ...res, note: assertFailure(res, 422, "ENTRADA_INVALIDA") };
  }],
  ["GET /rota-inexistente -> 404", async () => {
    const res = await request("GET", "/rota-inexistente");
    return { ...res, note: assertFailure(res, 404, "ROTA_DESCONHECIDA") };
  }],
  ["GET /explain -> 405", async () => {
    const res = await request("GET", "/explain");
    return { ...res, note: assertFailure(res, 405, "METODO_INVALIDO") };
  }],
];

const preflight = (origin) => request("OPTIONS", "/explain", { headers: {
  Origin: origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
} });

if (corsAllowed) {
  checks.push([`CORS permitido para ${corsAllowed}`, async () => {
    const pre = await preflight(corsAllowed);
    assert(pre.status === 200, `preflight HTTP ${pre.status}`);
    assert(pre.headers.get("access-control-allow-origin") === corsAllowed, "preflight sem a origem permitida");
    const res = await request("GET", "/health", { headers: { Origin: corsAllowed } });
    assert(res.headers.get("access-control-allow-origin") === corsAllowed, "resposta sem a origem permitida");
    return { ...res, note: "allow-origin ecoado" };
  }]);
}
if (corsDenied) {
  checks.push([`CORS negado para ${corsDenied}`, async () => {
    const pre = await preflight(corsDenied);
    assert(pre.status >= 400 && pre.status < 500, `preflight deveria falhar com 4xx, recebido ${pre.status}`);
    assert(!pre.headers.get("access-control-allow-origin"), "preflight liberou a origem");
    const res = await request("GET", "/health", { headers: { Origin: corsDenied } });
    const allow = res.headers.get("access-control-allow-origin");
    assert(!allow, `resposta liberou a origem (${allow})`);
    return { ...res, note: `preflight ${pre.status}, sem allow-origin` };
  }]);
}

console.log(`Smoke da API em ${baseUrl}`);
let failures = 0;
for (const [name, run] of checks) {
  try {
    const result = await run();
    console.log(`ok    ${name} (HTTP ${result.status}, ${result.ms} ms${result.note ? `, ${result.note}` : ""})`);
  } catch (error) {
    failures++;
    const cause = error?.cause?.code ? ` (${error.cause.code})` : "";
    const reason = error?.name === "TimeoutError" ? `tempo esgotado apos ${TIMEOUT_MS} ms` : `${error?.message ?? error}${cause}`;
    console.log(`FALHA ${name}: ${reason}`);
  }
}
console.log(`${checks.length - failures}/${checks.length} verificacoes passaram.`);
if (failures > 0) process.exitCode = 1;
