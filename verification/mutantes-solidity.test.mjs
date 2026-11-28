import assert from "node:assert/strict";
import { test } from "node:test";
import { classifyRun, parseSuite } from "./mutantes-solidity.mjs";

const green = `  test/Token.t.sol:TokenTest
    ✔ test_Transfer()
  test/Other.t.sol:TokenTest
    ✔ test_Transfer()
  2 passing`;
const red = `  test/Token.t.sol:TokenTest
    1) test_Transfer()
  test/Other.t.sol:TokenTest
    ✔ test_Transfer()
  1 passing
  1 failing
  1) TokenTest#test_Transfer()
    Error: assertion failed: expected 2, got 1`;

const baseline = parseSuite({ status: 0 }, green);

test("conta uma falha explícita no arquivo certo", () => {
  assert.equal(baseline.complete, true);
  assert.deepEqual(classifyRun(baseline, parseSuite({ status: 1 }, red)), {
    status: "morto", failed: ["test/Token.t.sol:TokenTest#test_Transfer()"],
  });
});

test("conta uma suíte integralmente verde como sobrevivente", () => {
  assert.deepEqual(classifyRun(baseline, baseline), { status: "sobrevivente", failed: [] });
});

test("saída incompleta, processo abortado e inventário alterado são erros de campanha", () => {
  for (const [result, output] of [
    [{ status: 1 }, ""],
    [{ status: 1 }, red.replace(/  1 failing[\s\S]*/, "")],
    [{ status: 1 }, red.replace(/  1\) TokenTest#[\s\S]*/, "")],
    [{ status: 1 }, red.replace(/    Error:.*/, "")],
    [{ status: 1 }, red.replace("1 passing", "2 passing")],
    [{ status: 1 }, red.replace("test/Other.t.sol", "test/Unexpected.t.sol")],
    [{ status: 0 }, red],
    [{ status: null, signal: "SIGTERM" }, red],
    [{ status: 1, error: new Error("spawn failed") }, red],
  ]) {
    assert.deepEqual(classifyRun(baseline, parseSuite(result, output)), { status: "erro-campanha", failed: [] });
  }
});

test("distingue erro de compilação e de infraestrutura de falha de teste", () => {
  assert.deepEqual(classifyRun(baseline, parseSuite({ status: 1 }, "Compilation failed")), {
    status: "nao-compila", failed: [],
  });
  assert.deepEqual(classifyRun(baseline, parseSuite({ status: 1 }, "std::bad_alloc")), {
    status: "erro-infra", failed: [],
  });
});
