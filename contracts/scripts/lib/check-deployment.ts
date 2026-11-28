import assert from "node:assert/strict";
import hre from "hardhat";
import { encodeAbiParameters, getAddress, isAddressEqual, keccak256, stringToHex, zeroHash, type Hex } from "viem";
import { roleHash } from "../../ignition/modules/GlinaNexus.ts";
import { expectedDeploymentBytecode } from "./deployment-bytecode.ts";
import { assertSeparateDeployer, roleNames } from "./deployment-parameters.ts";
import type { deploymentContext } from "./deployment.ts";

export async function checkDeployment({ contracts, params, deployer, client }: Awaited<ReturnType<typeof deploymentContext>>) {
  assertSeparateDeployer(params, deployer);
  const { identity, share, brl, eur, usd, gbp, oracle, market } = contracts;
  const traded = [[eur, "EUR"], [usd, "USD"], [gbp, "GBP"]] as const;
  const tokenRoles = {
    POLICY_ADMIN_ROLE: params.policyAdmin, ISSUER_ROLE: params.issuer,
    REDEEMER_ROLE: params.redeemer, PAUSER_ROLE: params.pauser,
  };
  const assignments = [
    [identity, { REGISTRAR_ROLE: params.registrar }],
    [oracle, { ATTESTOR_ROLE: params.attestor }],
    [share, tokenRoles], [brl, tokenRoles], [eur, tokenRoles], [usd, tokenRoles], [gbp, tokenRoles],
    [market, { MARKET_ADMIN_ROLE: params.pauser, FEE_ADMIN_ROLE: params.policyAdmin }],
  ] as const;
  const wallets = [deployer, ...roleNames.map((name) => params[name])];
  for (const [contract, roles] of assignments) {
    for (const [role, holder] of Object.entries({ ...roles, DEFAULT_ADMIN_ROLE: params.admin })) {
      const hash = roleHash(role);
      assert.equal(await contract.read.getRoleAdmin([hash]), zeroHash, `${contract.address}: administrador de ${role}`);
      const memberships = await Promise.all(wallets.map((wallet) => contract.read.hasRole([hash, wallet])));
      for (const [index, wallet] of wallets.entries()) {
        assert.equal(memberships[index], isAddressEqual(holder, wallet), `${contract.address}: ${role} em ${wallet}`);
      }
    }
  }
  // Oito endereços distintos e bytecode exato de cada um, com os imutáveis do oráculo
  // (domínio EIP-712) e do mercado (token de pagamento e hash do código das moedas).
  const addresses = {
    identity: identity.address, share: share.address, brl: brl.address, eur: eur.address,
    usd: usd.address, gbp: gbp.address, oracle: oracle.address, market: market.address,
  };
  assert.equal(new Set(Object.values(addresses).map((address) => getAddress(address))).size, 8, "Oito endereços distintos.");
  const expectedCode = await expectedDeploymentBytecode(addresses, await client.getChainId());
  for (const [name, address] of Object.entries(addresses) as [keyof typeof addresses, Hex][]) {
    assert.equal(await client.getCode({ address }), expectedCode[name], `${name}: bytecode.`);
  }
  const currencyArtifact = await hre.artifacts.readArtifact("TokenizedCurrency");
  assert.equal(await market.read.currencyCodeHash(), keccak256(currencyArtifact.deployedBytecode as Hex));
  assert.equal(await identity.read.permanentlyExcluded([market.address]), true, "Mercado excluído do registro.");
  assert.equal(await identity.read.isVerified([market.address]), false, "Mercado sem credencial.");

  for (const [token, policy] of [
    [share, params.sharePolicy], [brl, params.brlPolicy], [eur, params.eurPolicy],
    [usd, params.usdPolicy], [gbp, params.gbpPolicy],
  ] as const) {
    assert(isAddressEqual(await token.read.identity(), identity.address), "Registro de identidade divergente.");
    assert.equal(await token.read.policyVersion(), 1, "Versão inicial da política.");
    assert.equal(await token.read.paused(), false);
    const actual = await token.read.policy();
    for (const key of ["maxBalance", "allowedGroups", "lockupSeconds"] as const) {
      assert.equal(actual[key], policy[key], `${token.address}: ${key}`);
    }
    const encoded = encodeAbiParameters([{ type: "uint256" }, { type: "uint256" }, { type: "uint64" }],
      [policy.maxBalance, policy.allowedGroups, policy.lockupSeconds]);
    assert.equal(await token.read.policyHash(), keccak256(encoded), `${token.address}: compromisso da política.`);
    assert.equal(await token.read.balanceOf([market.address]), 0n, `${token.address}: saldo do mercado.`);
    assert.deepEqual(await token.read.canIssue([market.address, 1n]), [false, 3], `${token.address}: emissão ao mercado.`);
  }
  for (const [token, code] of [[brl, "BRL"], ...traded] as const) {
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
  for (const [token, code] of traded) assert.equal(await market.read.isListed([token.address]), true, `${code} listado.`);
  // A listagem só é enumerável por eventos; aqui confere que nenhum contrato do deploy além de
  // EUR, USD e GBP está listado.
  for (const [contract, name] of [[brl, "BRL"], [share, "cota"], [identity, "registro"], [oracle, "oráculo"], [market, "mercado"]] as const) {
    assert.equal(await market.read.isListed([contract.address]), false, `${name} não listado.`);
  }
  assert.equal(await market.read.paused(), false);
  const adminIsContract = !!(await client.getCode({ address: params.admin }));
  console.log(`Check OK | 8 contratos | raiz presente (${adminIsContract ? "contrato" : "EOA"}), hierarquia e papéis conferidos, deployer removido, políticas v1, oráculo EIP-712 v1 e mercado BRL com EUR/USD/GBP listados, sem credencial e sem saldo.`);
}

