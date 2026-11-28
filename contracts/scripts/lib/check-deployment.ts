import assert from "node:assert/strict";
import { isAddressEqual, stringToHex } from "viem";
import { roleHash } from "../../ignition/modules/GlinaNexus.ts";
import { assertSeparateDeployer, roleNames } from "./deployment-parameters.ts";
import type { deploymentContext } from "./deployment.ts";

export async function checkDeployment({ contracts, params, deployer, client }: Awaited<ReturnType<typeof deploymentContext>>) {
  assertSeparateDeployer(params, deployer);
  const { identity, share, brl, eur, oracle, market } = contracts;
  const tokenRoles = {
    POLICY_ADMIN_ROLE: params.policyAdmin, ISSUER_ROLE: params.issuer,
    REDEEMER_ROLE: params.redeemer, PAUSER_ROLE: params.pauser,
  };
  const assignments = [
    [identity, { REGISTRAR_ROLE: params.registrar }],
    [oracle, { ATTESTOR_ROLE: params.attestor }],
    [share, tokenRoles], [brl, tokenRoles], [eur, tokenRoles],
    [market, { MARKET_ADMIN_ROLE: params.pauser, FEE_ADMIN_ROLE: params.policyAdmin }],
  ] as const;
  const wallets = [deployer, ...roleNames.map((name) => params[name])];
  for (const [contract, roles] of assignments) {
    for (const [role, holder] of Object.entries({ ...roles, DEFAULT_ADMIN_ROLE: params.admin })) {
      const memberships = await Promise.all(wallets.map((wallet) => contract.read.hasRole([roleHash(role), wallet])));
      for (const [index, wallet] of wallets.entries()) {
        assert.equal(memberships[index], isAddressEqual(holder, wallet), `${contract.address}: ${role} em ${wallet}`);
      }
    }
  }

  for (const [token, policy] of [[share, params.sharePolicy], [brl, params.brlPolicy], [eur, params.eurPolicy]] as const) {
    assert(isAddressEqual(await token.read.identity(), identity.address), "Registro de identidade divergente.");
    assert.equal(await token.read.policyVersion(), 1, "Versão inicial da política.");
    assert.equal(await token.read.paused(), false);
    const actual = await token.read.policy();
    for (const key of ["maxBalance", "allowedGroups", "lockupSeconds"] as const) {
      assert.equal(actual[key], policy[key], `${token.address}: ${key}`);
    }
  }
  for (const [token, code] of [[brl, "BRL"], [eur, "EUR"]] as const) {
    assert(isAddressEqual(await token.read.reserveOracle(), oracle.address), `${code}: oráculo divergente.`);
    assert.equal(await token.read.currencyCode(), stringToHex(code));
    assert.equal(await token.read.decimals(), 2);
    assert.equal(await token.read.minCoverageBps(), BigInt(params.minimumCoverageBps));
  }
  assert.equal(await share.read.decimals(), 0);
  const [, name, version, chainId, verifyingContract] = await oracle.read.eip712Domain();
  assert.equal(name, "Glina ReserveOracle");
  assert.equal(version, "1");
  assert.equal(chainId, BigInt(await client.getChainId()));
  assert(isAddressEqual(verifyingContract, oracle.address));
  assert(isAddressEqual(await market.read.paymentToken(), brl.address));
  assert(isAddressEqual(await market.read.feeRecipient(), params.treasury));
  assert.equal(await market.read.feeBps(), params.feeBps);
  assert.equal(await market.read.isListed([eur.address]), true);
  assert.equal(await market.read.isListed([brl.address]), false);
  assert.equal(await market.read.isListed([share.address]), false);
  assert.equal(await market.read.paused(), false);
  console.log("Check OK | 6 contratos | papéis separados, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL/EUR.");
}

