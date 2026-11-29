import { defineChain, getAddress } from 'viem';
import manifest from './data/deployment-t1.json';
import { contractConfig, contractNames, sepoliaChainId, sepoliaExplorer, validatePublicConfig } from './deployment-config';
import type { Contract } from './deployment-config';

export { contractNames } from './deployment-config';

export const currencies = ['EUR', 'USD', 'GBP', 'BRL'] as const;
export const tradedCurrencies = ['EUR', 'USD', 'GBP'] as const;
export const assets = ['COTAS', ...currencies] as const;
export type Asset = (typeof assets)[number];
export type Currency = (typeof currencies)[number];

const config = validatePublicConfig({
  NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL,
  NEXT_PUBLIC_CHAIN_ID: process.env.NEXT_PUBLIC_CHAIN_ID,
  NEXT_PUBLIC_EXPLORER_URL: process.env.NEXT_PUBLIC_EXPLORER_URL,
  NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS: process.env.NEXT_PUBLIC_IDENTITY_REGISTRY_ADDRESS,
  NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS: process.env.NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS,
  NEXT_PUBLIC_EUR_ADDRESS: process.env.NEXT_PUBLIC_EUR_ADDRESS,
  NEXT_PUBLIC_USD_ADDRESS: process.env.NEXT_PUBLIC_USD_ADDRESS,
  NEXT_PUBLIC_GBP_ADDRESS: process.env.NEXT_PUBLIC_GBP_ADDRESS,
  NEXT_PUBLIC_BRL_ADDRESS: process.env.NEXT_PUBLIC_BRL_ADDRESS,
  NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS: process.env.NEXT_PUBLIC_RESERVE_ORACLE_ADDRESS,
  NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS: process.env.NEXT_PUBLIC_SECONDARY_MARKET_ADDRESS,
}, manifest);

export const addresses = Object.fromEntries(contractNames.map((name) => {
  const value = config.addresses[name];
  return [name, value ? getAddress(value) : undefined];
})) as Record<Contract, ReturnType<typeof getAddress> | undefined>;
export const invalidAddresses = contractNames.filter((name) => config.errors.includes(contractConfig[name][0]));
export const isDemo = config.isDemo;
/** Origem da API do assistente de proposta; sem ela o painel do agente não aparece. */
export const apiUrl = config.apiUrl;
export const onChainEnabled = !isDemo && config.errors.length === 0;
export const validChain = !config.errors.includes('NEXT_PUBLIC_CHAIN_ID');
export const demoLabel = 'Demonstração (dados fictícios)';

export const chain = defineChain({
  id: sepoliaChainId,
  name: 'Sepolia',
  nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 },
  rpcUrls: { default: { http: [] } },
  blockExplorers: { default: { name: 'Etherscan', url: sepoliaExplorer } },
});

export function explorerLink(type: 'address' | 'tx' | 'block', value: string) {
  return `${sepoliaExplorer}/${type}/${value}`;
}

export function assetAddress(asset: Asset) {
  return addresses[asset === 'COTAS' ? 'RestrictedShare' : asset];
}

export function decimals(asset: Asset) {
  return asset === 'COTAS' ? 0 : 2;
}
