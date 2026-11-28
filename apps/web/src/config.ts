import { defineChain, getAddress, isAddress, zeroAddress } from 'viem';

export const currencies = ['EUR', 'USD', 'GBP', 'BRL'] as const;
export const tradedCurrencies = ['EUR', 'USD', 'GBP'] as const;
export const assets = ['COTAS', ...currencies] as const;
export type Asset = (typeof assets)[number];
export type Currency = (typeof currencies)[number];

const rawAddresses = {
  IdentityRegistry: process.env.NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS,
  RestrictedShare: process.env.NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS,
  EUR: process.env.NEXT_PUBLIC_EUR_ADDRESS,
  USD: process.env.NEXT_PUBLIC_USD_ADDRESS,
  GBP: process.env.NEXT_PUBLIC_GBP_ADDRESS,
  BRL: process.env.NEXT_PUBLIC_BRL_ADDRESS,
  ReserveOracle: process.env.NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS,
  SecondaryMarket: process.env.NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS,
};

export type Contract = keyof typeof rawAddresses;
export const contractNames = Object.keys(rawAddresses) as Contract[];
export const addresses = Object.fromEntries(contractNames.map((name) => {
  const value = rawAddresses[name]?.trim();
  return [name, value && isAddress(value) && value.toLowerCase() !== zeroAddress ? getAddress(value) : undefined];
})) as Record<Contract, ReturnType<typeof getAddress> | undefined>;
export const invalidAddresses = contractNames.filter((name) => rawAddresses[name]?.trim() && !addresses[name]);
export const isDemo = contractNames.every((name) => !rawAddresses[name]?.trim());
export const demoLabel = 'Demonstração (dados fictícios)';

const chainValue = process.env.NEXT_PUBLIC_CHAIN_ID?.trim() || '11155111';
export const validChain = /^\d+$/.test(chainValue) && Number.isSafeInteger(Number(chainValue)) && Number(chainValue) > 0;
const chainId = validChain ? Number(chainValue) : 11155111;
function explorerBase() {
  try {
    const url = new URL(process.env.NEXT_PUBLIC_EXPLORER_URL ?? '');
    if (url.protocol === 'https:' && !url.username && !url.password && !url.search && !url.hash) {
      return url.href.replace(/\/+$/, '');
    }
  } catch {
    // Uma rede sem explorador configurado ainda permite consultar o hash.
  }
  return chainId === 11155111 ? 'https://sepolia.etherscan.io' : undefined;
}
const explorer = explorerBase();

export const chain = defineChain({
  id: chainId,
  name: chainId === 11155111 ? 'Sepolia' : `Rede ${chainId}`,
  nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 },
  rpcUrls: { default: { http: [] } },
  blockExplorers: explorer ? { default: { name: 'Etherscan', url: explorer } } : undefined,
});

export function explorerLink(type: 'address' | 'tx', value: string) {
  return explorer ? `${explorer}/${type}/${value}` : undefined;
}

export function assetAddress(asset: Asset) {
  return addresses[asset === 'COTAS' ? 'RestrictedShare' : asset];
}

export function decimals(asset: Asset) {
  return asset === 'COTAS' ? 0 : 2;
}
