import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:http";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("smoke-api.mjs", import.meta.url));
const explanation = {
  titulo: "Título", explicacao: "Texto", acao_sugerida: "Ação", quem_resolve: "Usuário", severidade: "aviso",
};

function response(method, path, raw) {
  const error = (status, codigo) => [status, { detail: { codigo, mensagem: "Teste" } }];
  if (path === "/health") return [200, { status: "ok" }];
  if (path === "/policies/catalogo") return [200, { motivos: [{}], erros: [{}] }];
  if (path === "/explain" && method === "GET") return error(405, "METODO_INVALIDO");
  let body;
  try { body = JSON.parse(raw); } catch { body = {}; }
  if (path === "/explain") {
    if (body.revert_data) return [200, { codigo: "TokenPaused", ...explanation }];
    if (body.reason === "RECIPIENT_NOT_APPROVED") return [200, { codigo: body.reason, ...explanation }];
    return error(422, body.reason ? "MOTIVO_DESCONHECIDO" : "ENTRADA_INVALIDA");
  }
  if (path === "/quote") {
    if (!body.exemplo && !(body.Q > 0)) return error(422, "ENTRADA_INVALIDA");
    return [200, { linhas: [{}], resultados: { B: "620.00" }, avisos: [] }];
  }
  return error(404, "ROTA_DESCONHECIDA");
}

async function smoke(mutate = () => {}) {
  const server = createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const body = Buffer.concat(chunks).toString();
    const [status, payload] = response(req.method, req.url, body);
    mutate(req, body, payload);
    res.writeHead(status, { "Content-Type": "application/json" });
    res.end(JSON.stringify(payload));
  }).listen(0, "127.0.0.1");
  await once(server, "listening");
  try {
    const child = spawn(process.execPath, [script, `http://127.0.0.1:${server.address().port}`]);
    let output = "";
    child.stdout.setEncoding("utf8").on("data", (chunk) => { output += chunk; });
    const [code] = await once(child, "close");
    return { code, output };
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}

describe("contrato de corpo do smoke", () => {
  it("aceita respostas completas", async () => {
    const { code, output } = await smoke();
    assert.equal(code, 0, output);
  });

  it("recusa cotação explícita incompleta mesmo com HTTP 200", async () => {
    const { code, output } = await smoke((req, raw, payload) => {
      if (req.url === "/quote" && raw.includes('"Q":100')) delete payload.resultados;
    });
    assert.equal(code, 1, output);
    assert.match(output, /FALHA POST \/quote \(entrada explicita\): resultados ausentes/);
  });

  it("recusa código de revert inesperado e código ou mensagem de erro inválidos", async () => {
    const { code, output } = await smoke((req, raw, payload) => {
      if (raw.includes("revert_data")) payload.codigo = "OUTRO";
      if (payload.detail?.codigo === "MOTIVO_DESCONHECIDO") payload.detail.codigo = "";
      if (payload.detail?.codigo === "ROTA_DESCONHECIDA") payload.detail.mensagem = " ";
    });
    assert.equal(code, 1, output);
    assert.match(output, /FALHA POST \/explain \(retorno de revert\): codigo inesperado/);
    assert.match(output, /FALHA POST \/explain motivo desconhecido -> 422: esperado detail.codigo MOTIVO_DESCONHECIDO/);
    assert.match(output, /FALHA GET \/rota-inexistente -> 404: detail.mensagem ausente/);
  });
});
