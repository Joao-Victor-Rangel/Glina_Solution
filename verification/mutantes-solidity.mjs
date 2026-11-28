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
const workBase = path.resolve(args.work ?? path.join(os.tmpdir(), "glina-mutantes-solidity"));
const profile = args.profile ?? "default";
const contracts = path.join(root, "contracts");
const mutantsDir = path.join(root, "verification", "certora", "mutantes");

function prepare(work) {
  for (const entry of ["hardhat.config.ts", "package.json", "remappings.txt", "scripts", "src", "test"]) {
    fs.cpSync(path.join(contracts, entry), path.join(work, entry), { recursive: true });
  }
  const link = path.join(work, "node_modules");
  const target = fs.realpathSync(path.join(contracts, "node_modules"));
  fs.symlinkSync(target, link, process.platform === "win32" ? "junction" : "dir");
}

export function parseSuite(result, output) {
  // O reporter 3.23.0 imprime falhas duas vezes: na suíte e após o resumo.
  const passing = new Set();
  const failures = new Map();
  const details = new Set();
  const seen = new Set();
  const counts = new Map();
  let suite;
  let failureDetail;
  let invalid = false;
  for (const line of output.split(/\r?\n/)) {
    const count = line.match(/^  (\d+) (passing|failing|skipped)\s*$/);
    if (count) {
      invalid ||= counts.has(count[2]);
      counts.set(count[2], Number(count[1]));
      continue;
    }
    if (counts.size > 0) {
      const detail = line.match(/^  (\d+)\) (\S+#\w+\([^)]*\))\s*$/);
      if (detail) {
        const index = Number(detail[1]);
        invalid ||= details.has(index) || failures.get(index)?.split(":").at(-1) !== detail[2];
        failureDetail = index;
      } else if (failureDetail !== undefined && /^    Error: \S/.test(line)) {
        details.add(failureDetail);
        failureDetail = undefined;
      }
    }
    const header = line.match(/^  (test\/.+\.sol:\S+)\s*$/);
    if (header) {
      invalid ||= counts.size > 0;
      suite = header[1];
    }
    const test = line.match(/^    (✔|(\d+)\)|-) (\w+\([^)]*\))/u);
    if (test) {
      const name = `${suite}#${test[3]}`;
      invalid ||= !suite || counts.size > 0 || seen.has(name) || test[1] === "-";
      seen.add(name);
      if (test[1] === "✔") {
        passing.add(name);
      } else if (test[2]) {
        const index = Number(test[2]);
        invalid ||= index !== failures.size + 1;
        failures.set(index, name);
      }
    }
  }
  const processError = Boolean(result.error || result.signal || !Number.isInteger(result.status));
  const complete = !processError && !invalid && seen.size > 0 &&
    counts.get("passing") === passing.size && (counts.get("failing") ?? 0) === failures.size &&
    (counts.get("skipped") ?? 0) === 0 && details.size === failures.size &&
    result.status === (failures.size === 0 ? 0 : 1);
  const summary = [...counts].map(([kind, count]) => `${count} ${kind}`);
  const compiled = !/Compilation failed|CompilerError|DeclarationError|TypeError:/.test(output);
  const infra = /bad_alloc|bad allocation|ENOSPC|ENOMEM/.test(output);
  return { exit: result.status, processError, passing, failures, seen, summary, compiled, infra, complete };
}

export function classifyRun(baseline, run) {
  if (run.infra) return { status: "erro-infra", failed: [] };
  if (run.processError) return { status: "erro-campanha", failed: [] };
  if (!run.compiled && run.exit !== 0 && run.seen.size === 0) return { status: "nao-compila", failed: [] };
  if (!run.complete || run.seen.size !== baseline.passing.size ||
      [...run.seen].some((test) => !baseline.passing.has(test))) {
    return { status: "erro-campanha", failed: [] };
  }
  const failed = [...run.failures.values()].sort();
  return { status: failed.length > 0 ? "morto" : "sobrevivente", failed };
}

function runSuite(work, label) {
  const started = Date.now();
  const hardhat = path.join(work, "node_modules", "hardhat");
  const manifest = JSON.parse(fs.readFileSync(path.join(hardhat, "package.json"), "utf8"));
  const cli = path.join(hardhat, manifest.bin.hardhat);
  const result = spawnSync(process.execPath, [cli, "test", "solidity", "--test-profile", profile], {
    cwd: work,
    encoding: "utf8",
    env: { ...process.env, HARDHAT_DISABLE_TELEMETRY_PROMPT: "true", DO_NOT_TRACK: "1", NO_COLOR: "1" },
    maxBuffer: 64 * 1024 * 1024,
  });
  const stdout = result.stdout ?? "";
  const output = `${stdout}\n${result.stderr ?? ""}\n${result.error ?? ""}${result.signal ?? ""}`;
  fs.writeFileSync(path.join(work, `saida-${label}.txt`), output);
  return { ...parseSuite(result, output),
    seconds: (Date.now() - started) / 1000 };
}

function runWithRetry(work, label, attempts = 3) {
  let run;
  for (let i = 1; i <= attempts; i++) {
    run = runSuite(work, label);
    if (!run.infra) return { ...run, attempts: i };
    console.log(`${label}: erro de infraestrutura (memória/disco), tentativa ${i}/${attempts}`);
  }
  return { ...run, attempts };
}

function mutate(work, dir, replaced) {
  for (const file of fs.readdirSync(dir).filter((f) => f.endsWith(".sol"))) {
    const source = fs.readFileSync(path.join(dir, file), "utf8").replaceAll("../../../../contracts/src/", "./");
    const target = path.join(work, "src", file);
    const original = fs.readFileSync(target);
    if (source !== original.toString("utf8")) {
      replaced.push({ file, original });
      fs.writeFileSync(target, source);
    }
  }
}

function restore(work, replaced) {
  for (const { file, original } of replaced) fs.writeFileSync(path.join(work, "src", file), original);
}

function main() {
  if (!["default", "deep"].includes(profile)) throw new Error("Use --profile default ou deep.");
  fs.mkdirSync(workBase, { recursive: true });
  const work = fs.mkdtempSync(path.join(workBase, "campanha-"));
  prepare(work);
  console.log(`Hardhat test solidity --test-profile ${profile} | cópia em ${work}`);
  const baseline = runWithRetry(work, "original");
  console.log(`original: exit=${baseline.exit} ${baseline.summary.join(", ")} (${baseline.seconds}s)`);
  if (!baseline.complete || baseline.infra || baseline.exit !== 0) {
    console.error("Erro de campanha: a suíte original precisa de um relatório completo e todos os testes aprovados.");
    return 2;
  }

  const git = spawnSync("git", ["rev-parse", "HEAD"], { cwd: root, encoding: "utf8" });
  const report = { profile, commit: git.stdout?.trim() || null, work,
    baseline: { summary: baseline.summary, passing: baseline.passing.size }, mutants: [] };
  for (const name of fs.readdirSync(mutantsDir).sort()) {
    const dir = path.join(mutantsDir, name);
    if (!fs.statSync(dir).isDirectory()) continue;
    const replaced = [];
    try {
      mutate(work, dir, replaced);
      if (replaced.length === 0) throw new Error("A variante não alterou nenhum fonte.");
      const run = runWithRetry(work, name);
      const { status, failed } = classifyRun(baseline, run);
      report.mutants.push({ name, files: replaced.map((r) => r.file), status, exit: run.exit,
        summary: run.summary, failed, seconds: run.seconds, attempts: run.attempts });
      console.log(`${name}: ${status} exit=${run.exit} ${run.summary.join(", ")} | falham: ${failed.join(", ") || "-"}`);
    } catch (error) {
      report.mutants.push({ name, files: replaced.map((r) => r.file), status: "erro-campanha",
        failed: [], error: error.message });
      console.error(`${name}: erro-campanha | ${error.message}`);
    } finally {
      restore(work, replaced);
    }
  }

  const killed = report.mutants.filter((m) => m.status === "morto").length;
  console.log(`Mutantes mortos pela suíte Solidity: ${killed}/${report.mutants.length}`);
  if (args.out) fs.writeFileSync(path.resolve(args.out), `${JSON.stringify(report, null, 2)}\n`);
  if (report.mutants.some((m) => m.status.startsWith("erro-"))) return 2;
  return killed === report.mutants.length ? 0 : 1;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  process.exitCode = main();
}
