import type { Abi } from 'viem';
import identity from '../abi/IdentityRegistry.json';
import share from '../abi/RestrictedShare.json';
import currency from '../abi/TokenizedCurrency.json';
import oracle from '../abi/ReserveOracle.json';
import market from '../abi/SecondaryMarket.json';
import type { Asset } from '../config';

export const abis = { identity, share, currency, oracle, market } as Record<
  'identity' | 'share' | 'currency' | 'oracle' | 'market', Abi
>;

export function assetAbi(asset: Asset) {
  return asset === 'COTAS' ? abis.share : abis.currency;
}

export type Policy = { maxBalance: bigint; allowedGroups: bigint; lockupSeconds: bigint };
