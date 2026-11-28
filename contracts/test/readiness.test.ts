// Testes dos scripts de deploy (node --test test/readiness.test.ts, em contracts/).
import assert from "node:assert/strict";
import { test } from "node:test";
import { getAddress, type Address } from "viem";
import { assertSeparateDeployer, defaults, isLocalAccount, localAccounts } from "../scripts/lib/deployment-parameters.ts";

test("rejeita o mesmo deployer e admin em minúsculas e checksum", () => {
  const admin = getAddress(defaults.admin);
  const deployer = admin.toLowerCase() as Address;
  assert.notEqual(deployer, admin);
  assert.throws(() => assertSeparateDeployer({ ...defaults, admin }, deployer), /deployer deve ser distinto/);
});

test("reconhece conta pública de simulação em qualquer grafia", () => {
  assert.equal(isLocalAccount(localAccounts[3].toLowerCase() as Address), true);
  assert.equal(isLocalAccount(getAddress("0x00000000000000000000000000000000000000aa")), false);
});
