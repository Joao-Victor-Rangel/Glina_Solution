import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";
import { keccak256, stringToHex, zeroHash } from "viem";
import { defaults } from "../../scripts/lib/deployment-parameters.ts";

export const roleHash = (name: string) =>
  name === "DEFAULT_ADMIN_ROLE" ? zeroHash : keccak256(stringToHex(name));

export default buildModule("GlinaNexus", (m) => {
  const bootstrap = m.getAccount(0);
  // The guarded Sepolia runner supplies all parameters explicitly.
  const parameter = <K extends keyof typeof defaults>(name: K) =>
    m.getParameter(name, defaults[name]);
  const roles = {
    admin: parameter("admin"),
    policyAdmin: parameter("policyAdmin"),
    issuer: parameter("issuer"),
    redeemer: parameter("redeemer"),
    pauser: parameter("pauser"),
    registrar: parameter("registrar"),
    attestor: parameter("attestor"),
    treasury: parameter("treasury"),
  };
  const identity = m.contract("IdentityRegistry", [bootstrap], { from: bootstrap });
  const oracle = m.contract("ReserveOracle", [bootstrap], { from: bootstrap });
  const share = m.contract("RestrictedShare", ["Glina Cota", "GCOTA", identity, bootstrap, parameter("sharePolicy")], { from: bootstrap });
  const brl = m.contract("TokenizedCurrency", ["Glina Real", "GBRL", stringToHex("BRL"), identity, bootstrap, parameter("brlPolicy")], { id: "BRL", from: bootstrap });
  const eur = m.contract("TokenizedCurrency", ["Glina Euro", "GEUR", stringToHex("EUR"), identity, bootstrap, parameter("eurPolicy")], { id: "EUR", from: bootstrap });
  const market = m.contract("SecondaryMarket", [brl, bootstrap, roles.treasury, parameter("feeBps")], { from: bootstrap });

  const brlOracle = m.call(brl, "setReserveOracle", [oracle], { from: bootstrap });
  const eurOracle = m.call(eur, "setReserveOracle", [oracle], { from: bootstrap });
  const brlCoverage = m.call(brl, "setMinCoverage", [parameter("minimumCoverageBps")], { from: bootstrap });
  const eurCoverage = m.call(eur, "setMinCoverage", [parameter("minimumCoverageBps")], { from: bootstrap });
  const exclusion = m.call(identity, "permanentlyExclude", [market], { from: bootstrap });
  const listing = m.call(market, "setAssetListed", [eur, true], { from: bootstrap, after: [exclusion] });

  const configuration = {
    identity: { contract: identity, assignments: { REGISTRAR_ROLE: roles.registrar }, setup: [exclusion], inherited: true },
    oracle: { contract: oracle, assignments: { ATTESTOR_ROLE: roles.attestor }, setup: [], inherited: false },
    share: { contract: share, assignments: tokenAssignments(), setup: [], inherited: true },
    brl: { contract: brl, assignments: tokenAssignments(), setup: [brlOracle, brlCoverage], inherited: true },
    eur: { contract: eur, assignments: tokenAssignments(), setup: [eurOracle, eurCoverage], inherited: true },
    market: { contract: market, assignments: { FEE_ADMIN_ROLE: roles.policyAdmin, MARKET_ADMIN_ROLE: roles.pauser }, setup: [listing], inherited: true },
  };

  function tokenAssignments() {
    return { POLICY_ADMIN_ROLE: roles.policyAdmin, ISSUER_ROLE: roles.issuer, REDEEMER_ROLE: roles.redeemer, PAUSER_ROLE: roles.pauser };
  }

  for (const [name, { contract, assignments, setup, inherited }] of Object.entries(configuration)) {
    const adminGrant = m.call(contract, "grantRole", [zeroHash, roles.admin], { id: `${name}_grant_admin`, from: bootstrap });
    const handover = Object.entries(assignments).map(([role, wallet]) => {
      const grant = m.call(contract, "grantRole", [roleHash(role), wallet], {
        id: `${name}_grant_${role}`, from: bootstrap, after: setup,
      });
      return inherited
        ? m.call(contract, "renounceRole", [roleHash(role), bootstrap], {
            id: `${name}_renounce_${role}`, from: bootstrap, after: [grant, ...setup],
          })
        : grant;
    });
    m.call(contract, "renounceRole", [zeroHash, bootstrap], {
      id: `${name}_renounce_admin`, from: bootstrap, after: [adminGrant, ...handover, ...setup],
    });
  }

  return { identity, share, brl, eur, oracle, market };
});
