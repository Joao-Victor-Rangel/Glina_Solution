import type { Address } from 'viem';
import type { Asset } from '../config';
import type { Policy } from '../lib/contracts';
import type { ReserveEvent, ReserveStatus } from '../lib/reserves';

export const demoAccount: Address = '0x000000000000000000000000000000000000d001';
export const demoApproved: Address = '0x000000000000000000000000000000000000d002';
export const demoUnapproved: Address = '0x000000000000000000000000000000000000d003';
export const demoDate = 1_795_953_600n;

export const demoAssets: Record<Asset, {
  balance: bigint; locked: bigint; until: bigint; version: number; policy: Policy;
}> = {
  COTAS: { balance: 120n, locked: 40n, until: demoDate + 604_800n, version: 3,
    policy: { maxBalance: 500n, allowedGroups: 6n, lockupSeconds: 604_800n } },
  EUR: { balance: 25_000n, locked: 0n, until: 0n, version: 1,
    policy: { maxBalance: 0n, allowedGroups: 6n, lockupSeconds: 0n } },
  USD: { balance: 40_000n, locked: 0n, until: 0n, version: 1,
    policy: { maxBalance: 0n, allowedGroups: 6n, lockupSeconds: 0n } },
  GBP: { balance: 8_000n, locked: 0n, until: 0n, version: 1,
    policy: { maxBalance: 0n, allowedGroups: 6n, lockupSeconds: 0n } },
  BRL: { balance: 150_000n, locked: 0n, until: 0n, version: 1,
    policy: { maxBalance: 0n, allowedGroups: 6n, lockupSeconds: 0n } },
};

export const demoRefs = {
  EUR: { reference: 600n, buy: 620n, redeem: 551n },
  USD: { reference: 500n, buy: 520n, redeem: 460n },
  GBP: { reference: 710n, buy: 740n, redeem: 660n },
};
export const demoFeeBps = 100n;
export const demoMarketOffers = [
  { id: 1n, currency: 'EUR', quantity: 10_000n, ask: 585n },
  { id: 2n, currency: 'USD', quantity: 5_000n, ask: 490n },
  { id: 3n, currency: 'GBP', quantity: 3_000n, ask: 700n },
] as const;

export const demoReserves: { currency: string; status: ReserveStatus; issuedAt: bigint; reserve: bigint; paused: boolean }[] =
  ([
    ['EUR', 10_000_000n, 9_500_000n, true],
    ['USD', 9_000_000n, 9_500_000n, true],
    ['GBP', 8_000_000n, 7_000_000n, false],
    ['BRL', 20_000_000n, 15_000_000n, true],
  ] as const).map(([currency, reserve, supply, valid]) => ({
    currency, reserve, issuedAt: demoDate - 86_400n, paused: false,
    status: { configured: true, valid, covered: valid && reserve >= supply, sequence: 1n,
      validUntil: valid ? demoDate + 86_400n : demoDate - 1n, effectiveReserve: reserve,
      supply, minCoverageBps: 10_000n, required: supply, maxIssuable: valid && reserve > supply ? reserve - supply : 0n },
  }));

export const demoReserveEvents: ReserveEvent[] = demoReserves.map((row, index) => ({
  currency: row.currency, name: 'AttestationRecorded', sequence: row.status.sequence, block: 0n, index,
  issuedAt: row.issuedAt, validUntil: row.status.validUntil, reserve: row.reserve,
}));
