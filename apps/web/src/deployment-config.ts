export const sepoliaChainId = 11155111;
export const sepoliaExplorer = 'https://sepolia.etherscan.io';

export const contractConfig = {
  IdentityRegistry: ['NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS', 'identity'],
  RestrictedShare: ['NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS', 'share'],
  EUR: ['NEXT_PUBLIC_EUR_ADDRESS', 'eur'],
  USD: ['NEXT_PUBLIC_USD_ADDRESS', 'usd'],
  GBP: ['NEXT_PUBLIC_GBP_ADDRESS', 'gbp'],
  BRL: ['NEXT_PUBLIC_BRL_ADDRESS', 'brl'],
  ReserveOracle: ['NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS', 'oracle'],
  SecondaryMarket: ['NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS', 'market'],
} as const;

export type Contract = keyof typeof contractConfig;
export const contractNames = Object.keys(contractConfig) as Contract[];
const deploymentKeys = new Set<string>(Object.values(contractConfig).map(([, key]) => key));
const publicVariables = new Set<string>(['NEXT_PUBLIC_CHAIN_ID', 'NEXT_PUBLIC_EXPLORER_URL',
  ...Object.values(contractConfig).map(([name]) => name)]);
// Variáveis de sistema que a própria Vercel injeta na build (nomes exatos, não um prefixo). O
// código da web não as lê, então o Next não as embute. Qualquer outro NEXT_PUBLIC_* continua
// recusado. Mantenha desligada a exposição automática de variáveis de sistema no projeto.
const vercelSystemVariables = new Set<string>(['ENV', 'URL', 'BRANCH_URL', 'PROJECT_PRODUCTION_URL', 'TARGET_ENV',
  'PROJECT_ID', 'DEPLOYMENT_ID', 'OBSERVABILITY_CLIENT_CONFIG', 'GIT_PROVIDER', 'GIT_REPO_SLUG', 'GIT_REPO_OWNER',
  'GIT_REPO_ID', 'GIT_COMMIT_REF', 'GIT_COMMIT_SHA', 'GIT_COMMIT_MESSAGE', 'GIT_COMMIT_AUTHOR_LOGIN',
  'GIT_COMMIT_AUTHOR_NAME', 'GIT_PREVIOUS_SHA', 'GIT_PULL_REQUEST_ID'].map((name) => `NEXT_PUBLIC_VERCEL_${name}`));

function nonZeroAddress(value: unknown): value is `0x${string}` {
  return typeof value === 'string' && /^0x[0-9a-fA-F]{40}$/.test(value) && !/^0x0{40}$/.test(value);
}

function record(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function approvedAddresses(manifest: unknown) {
  if (!record(manifest) || manifest.chainId !== sepoliaChainId || !record(manifest.addresses)) return;
  const entries = Object.entries(manifest.addresses);
  const addresses = new Map<string, string>();
  for (const [key, address] of entries) {
    if (!deploymentKeys.has(key) || !nonZeroAddress(address)) return;
    addresses.set(key, address.toLowerCase());
  }
  if (new Set(addresses.values()).size === addresses.size) return addresses;
}

export function validatePublicConfig(env: Record<string, string | undefined>, manifest: unknown) {
  const errors: string[] = [];
  const approved = approvedAddresses(manifest);
  if (!approved) errors.push('deployment-t1.json');

  const chain = env.NEXT_PUBLIC_CHAIN_ID?.trim();
  if (chain && chain !== String(sepoliaChainId)) errors.push('NEXT_PUBLIC_CHAIN_ID');
  const explorer = env.NEXT_PUBLIC_EXPLORER_URL?.trim();
  if (explorer && explorer !== sepoliaExplorer && explorer !== `${sepoliaExplorer}/`) {
    errors.push('NEXT_PUBLIC_EXPLORER_URL');
  }

  for (const name of Object.keys(env)) {
    if (!name.startsWith('NEXT_PUBLIC_') || publicVariables.has(name) || vercelSystemVariables.has(name)) continue;
    if ((name === 'NEXT_PUBLIC_API_URL' || name === 'NEXT_PUBLIC_RPC_URL') && !env[name]?.trim()) continue;
    errors.push(name);
  }

  const addresses: Partial<Record<Contract, `0x${string}`>> = {};
  let isDemo = true;
  for (const contract of contractNames) {
    const [name, key] = contractConfig[contract];
    const value = env[name]?.trim();
    if (!value) continue;
    isDemo = false;
    if (!nonZeroAddress(value) || approved?.get(key) !== value.toLowerCase()) errors.push(name);
    else addresses[contract] = value.toLowerCase() as `0x${string}`;
  }
  return { addresses: errors.length === 0 ? addresses : {}, errors, isDemo };
}
