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
  // BRL paga; EUR, USD e GBP são as moedas negociadas (SPEC, seções 1, 5 e 8).
  const currency = (code: "BRL" | "EUR" | "USD" | "GBP", name: string, policy: "brlPolicy" | "eurPolicy" | "usdPolicy" | "gbpPolicy") =>
    m.contract("TokenizedCurrency", [name, `G${code}`, stringToHex(code), identity, bootstrap, parameter(policy)], { id: code, from: bootstrap });
  const brl = currency("BRL", "Glina Real", "brlPolicy");
  const eur = currency("EUR", "Glina Euro", "eurPolicy");
  const usd = currency("USD", "Glina Dolar", "usdPolicy");
  const gbp = currency("GBP", "Glina Libra", "gbpPolicy");
  const market = m.contract("SecondaryMarket", [brl, bootstrap, roles.treasury, parameter("feeBps")], { from: bootstrap });

  const reserveSetup = (token: typeof brl, code: string) => [
    m.call(token, "setReserveOracle", [oracle], { id: `${code}_setReserveOracle`, from: bootstrap }),
    m.call(token, "setMinCoverage", [parameter("minimumCoverageBps")], { id: `${code}_setMinCoverage`, from: bootstrap }),
  ];
  const exclusion = m.call(identity, "permanentlyExclude", [market], { from: bootstrap });
  const listing = (token: typeof brl, code: string) =>
    m.call(market, "setAssetListed", [token, true], { id: `market_list_${code}`, from: bootstrap, after: [exclusion] });
  const listings = [listing(eur, "EUR"), listing(usd, "USD"), listing(gbp, "GBP")];

  const configuration = {
    identity: { contract: identity, assignments: { REGISTRAR_ROLE: roles.registrar }, setup: [exclusion], inherited: true },
    oracle: { contract: oracle, assignments: { ATTESTOR_ROLE: roles.attestor }, setup: [], inherited: false },
    share: { contract: share, assignments: tokenAssignments(), setup: [], inherited: true },
    brl: { contract: brl, assignments: tokenAssignments(), setup: reserveSetup(brl, "BRL"), inherited: true },
    eur: { contract: eur, assignments: tokenAssignments(), setup: reserveSetup(eur, "EUR"), inherited: true },
    usd: { contract: usd, assignments: tokenAssignments(), setup: reserveSetup(usd, "USD"), inherited: true },
    gbp: { contract: gbp, assignments: tokenAssignments(), setup: reserveSetup(gbp, "GBP"), inherited: true },
    market: { contract: market, assignments: { FEE_ADMIN_ROLE: roles.policyAdmin, MARKET_ADMIN_ROLE: roles.pauser }, setup: listings, inherited: true },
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

  return { identity, share, brl, eur, usd, gbp, oracle, market };
});
