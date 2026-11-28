import { readFile } from "node:fs/promises";
import { getAddress, isAddress, isAddressEqual, zeroAddress, type Address } from "viem";
import { mnemonicToAccount } from "viem/accounts";

export const roleNames = ["admin", "policyAdmin", "issuer", "redeemer", "pauser", "registrar", "attestor", "treasury"] as const;
export const policyNames = ["sharePolicy", "brlPolicy", "eurPolicy", "usdPolicy", "gbpPolicy"] as const;
export const localAccounts = Array.from({ length: 20 }, (_, addressIndex) =>
  mnemonicToAccount("test test test test test test test test test test test junk", { addressIndex }).address,
);

const demoRoles = Object.fromEntries(roleNames.map((role, index) => [role, localAccounts[index + 1]])) as
  Record<(typeof roleNames)[number], Address>;
export const defaults = {
  ...demoRoles,
  sharePolicy: { maxBalance: 1000n, allowedGroups: 2n, lockupSeconds: 0n },
  brlPolicy: { maxBalance: 1_000_000n, allowedGroups: 2n, lockupSeconds: 0n },
  eurPolicy: { maxBalance: 1_000_000n, allowedGroups: 2n, lockupSeconds: 0n },
  usdPolicy: { maxBalance: 1_000_000n, allowedGroups: 2n, lockupSeconds: 0n },
  gbpPolicy: { maxBalance: 1_000_000n, allowedGroups: 2n, lockupSeconds: 0n },
  feeBps: 100,
  minimumCoverageBps: 10_000,
};

function integer(value: unknown, min: bigint, max: bigint, name: string) {
  if ((typeof value !== "string" || !/^\d+$/.test(value)) &&
      (typeof value !== "number" || !Number.isSafeInteger(value))) {
    throw new Error(`${name} deve ser um inteiro decimal (use texto para valores grandes).`);
  }
  const result = BigInt(value as string | number);
  if (result < min || result > max) throw new Error(`${name} fora dos limites.`);
  return result;
}

export function requiredAddress(value: unknown, name: string): Address {
  if (typeof value !== "string" || !isAddress(value) || isAddressEqual(value, zeroAddress)) {
    throw new Error(`Endereço ausente ou inválido: ${name}.`);
  }
  return getAddress(value);
}

export function isLocalAccount(address: Address) {
  return localAccounts.some((account) => isAddressEqual(account, address));
}

export async function externalParameters() {
  const path = process.env.GLINA_DEPLOY_PARAMETERS;
  if (!path) throw new Error("Defina GLINA_DEPLOY_PARAMETERS com o JSON revisado.");
  const { GlinaNexus: source } = JSON.parse((await readFile(path, "utf8")).replace(/^\uFEFF/, ""));
  const roles = Object.fromEntries(roleNames.map((name) => [name, requiredAddress(source?.[name], name)])) as typeof demoRoles;
  const targets = Object.values(roles).map((address) => getAddress(address));
  if (new Set(targets).size !== targets.length || targets.some(isLocalAccount)) {
    throw new Error("Use carteiras distintas, diferentes das contas públicas de simulação.");
  }
  const uint256Max = (1n << 256n) - 1n;
  const policies = Object.fromEntries(policyNames.map((name) => {
    const policy = source[name];
    return [name, {
      maxBalance: integer(policy?.maxBalance, 0n, uint256Max, `${name}.maxBalance`),
      allowedGroups: integer(policy?.allowedGroups, 1n, uint256Max, `${name}.allowedGroups`),
      lockupSeconds: integer(policy?.lockupSeconds, 0n, 730n * 86400n, `${name}.lockupSeconds`),
    }];
  })) as Pick<typeof defaults, (typeof policyNames)[number]>;
  return {
    ...roles,
    ...policies,
    feeBps: Number(integer(source.feeBps, 0n, 200n, "feeBps")),
    minimumCoverageBps: Number(integer(source.minimumCoverageBps, 10_000n, 30_000n, "minimumCoverageBps")),
  };
}

export function assertSeparateDeployer(params: typeof defaults, deployer: Address) {
  if (roleNames.some((name) => isAddressEqual(params[name], deployer))) {
    throw new Error("O deployer deve ser distinto de todos os papéis e da tesouraria.");
  }
}
