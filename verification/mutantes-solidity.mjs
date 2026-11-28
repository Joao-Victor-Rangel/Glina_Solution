#!/usr/bin/env node
// Controle negativo na suíte Solidity: roda `hardhat test solidity` contra cada
// variante de verification/certora/mutantes e lista os testes que falham.
//
// Nada em contracts/ é alterado. O script copia hardhat.config.ts, package.json,
// remappings.txt, scripts/, src/ e test/ para um diretório de trabalho, liga
// node_modules por junção (ou symlink), troca os fontes mutados nessa cópia e
// restaura os originais depois de cada variante.
//
// Uso (na raiz do repositório):
//   node verification/mutantes-solidity.mjs --work <dir-temporário> [--profile default|deep] [--out arquivo.json]
//
// Um mutante é "morto" quando ao menos um teste que passa na cópia original
// falha com a variante. Falha de compilação é registrada à parte (não conta
// como morte por teste).

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = Object.fromEntries(
  process.argv.slice(2).reduce((pairs, value, i, all) => {
    if (value.startsWith("--")) pairs.push([value.slice(2), all[i + 1]]);
    return pairs;
  }, []),
);
const work = path.resolve(args.work ?? path.join(os.tmpdir(), "glina-mutantes-solidity"));
const profile = args.profile ?? "default";
const contracts = path.join(root, "contracts");
const mutantsDir = path.join(root, "verification", "certora", "mutantes");

function prepare() {
  fs.mkdirSync(work, { recursive: true });
  for (const entry of ["hardhat.config.ts", "package.json", "remappings.txt", "scripts", "src", "test"]) {
    fs.rmSync(path.join(work, entry), { recursive: true, force: true });
    fs.cpSync(path.join(contracts, entry), path.join(work, entry), { recursive: true });
  }
  const link = path.join(work, "node_modules");
  if (!fs.existsSync(link)) {
    const target = fs.realpathSync(path.join(contracts, "node_modules"));
    fs.symlinkSync(target, link, process.platform === "win32" ? "junction" : "dir");
  }
}

function runSuite(label) {
  const started = Date.now();
  const result = spawnSync("npx", ["hardhat", "test", "solidity", "--test-profile", profile], {
    cwd: work,
    encoding: "utf8",
    shell: process.platform === "win32",
    env: { ...process.env, HARDHAT_DISABLE_TELEMETRY_PROMPT: "true", DO_NOT_TRACK: "1", NO_COLOR: "1" },
    maxBuffer: 64 * 1024 * 1024,
  });
  const output = `${result.stdout ?? ""}\n${result.stderr ?? ""}`;
  fs.writeFileSync(path.join(work, `saida-${label}.txt`), output);
  // Chave `arquivo:Contrato#teste`: o mesmo nome de teste aparece em mais de um contrato.
  const passing = new Set();
  let suite = "";
  for (const line of output.split(/\r?\n/)) {
    const header = line.match(/^\s{2}(test\/\S+\.sol:\S+)\s*$/);
    if (header) suite = header[1];
    const match = line.match(/^\s*✔\s+([A-Za-z0-9_]+)\(/);
    if (match) passing.add(`${suite}#${match[1]}`);
  }
  const summary = (output.match(/^\s*\d+ (passing|failing)\b.*$/gm) ?? []).map((s) => s.trim());
  const compiled = !/Compilation failed|CompilerError|DeclarationError|TypeError:/.test(output);
  // Falta de memória ou disco na máquina não é resultado do mutante.
  const infra = /bad_alloc|bad allocation|ENOSPC|ENOMEM/.test(output);
  return { exit: result.status, passing, summary, compiled, infra, seconds: (Date.now() - started) / 1000 };
}

function runWithRetry(label, attempts = 3) {
  let run;
  for (let i = 1; i <= attempts; i++) {
    run = runSuite(label);
    if (!run.infra) return { ...run, attempts: i };
    console.log(`${label}: erro de infraestrutura (memória/disco), tentativa ${i}/${attempts}`);
  }
  return { ...run, attempts };
}

function mutate(dir) {
  const replaced = [];
  for (const file of fs.readdirSync(dir).filter((f) => f.endsWith(".sol"))) {
    const source = fs.readFileSync(path.join(dir, file), "utf8").replaceAll("../../../../contracts/src/", "./");
    const target = path.join(work, "src", file);
    const original = fs.readFileSync(target, "utf8");
    if (source !== original) {
      fs.writeFileSync(target, source);
      replaced.push({ file, original });
    }
  }
  return replaced;
}

function restore(replaced) {
  for (const { file, original } of replaced) fs.writeFileSync(path.join(work, "src", file), original);
}

prepare();
console.log(`Hardhat test solidity --test-profile ${profile} | cópia em diretório de trabalho temporário`);
const baseline = runWithRetry("original");
console.log(`original: exit=${baseline.exit} ${baseline.summary.join(", ")} (${baseline.seconds}s)`);
if (baseline.exit !== 0) {
  console.error("A suíte original não passa na cópia. Nenhum mutante foi avaliado.");
  process.exit(2);
}

const report = { profile, commit: null, baseline: { summary: baseline.summary, passing: baseline.passing.size }, mutants: [] };
const git = spawnSync("git", ["rev-parse", "HEAD"], { cwd: root, encoding: "utf8" });
report.commit = git.stdout.trim();
for (const name of fs.readdirSync(mutantsDir).sort()) {
  const dir = path.join(mutantsDir, name);
  if (!fs.statSync(dir).isDirectory()) continue;
  const replaced = mutate(dir);
  let run;
  try {
    run = runWithRetry(name);
  } finally {
    restore(replaced);
  }
  const failed = [...baseline.passing].filter((test) => !run.passing.has(test)).sort();
  const status = run.infra ? "erro-infra" : !run.compiled ? "nao-compila" : failed.length > 0 ? "morto" : "sobrevivente";
  report.mutants.push({
    name, files: replaced.map((r) => r.file), status, exit: run.exit, summary: run.summary,
    failed: run.compiled && !run.infra ? failed : [], seconds: run.seconds, attempts: run.attempts,
  });
  const shown = report.mutants.at(-1).failed;
  console.log(`${name}: ${status} exit=${run.exit} ${run.summary.join(", ")} | falham: ${shown.join(", ") || "-"}`);
}

const killed = report.mutants.filter((m) => m.status === "morto").length;
console.log(`Mutantes mortos pela suíte Solidity: ${killed}/${report.mutants.length}`);
if (args.out) fs.writeFileSync(path.resolve(args.out), `${JSON.stringify(report, null, 2)}\n`);
process.exit(killed === report.mutants.length ? 0 : 1);
