import { addresses, tradedCurrencies } from '../config';
import { read, type Clients } from './chain';
import { abis } from './contracts';
import type { Address, Hex } from 'viem';

export type TradedCurrency = (typeof tradedCurrencies)[number];
export type ProposalCommitments = {
  feeRecipient: Address;
  assetPolicyVersion: number;
  paymentPolicyVersion: number;
  assetPolicyHash: Hex;
  paymentPolicyHash: Hex;
};
export type Offer = {
  id: bigint; currency: TradedCurrency; quantity: bigint; ask: bigint; expiry: bigint;
  status: number; seller?: Address; token?: Address; hash?: Hex; allowance?: bigint;
  commitments?: ProposalCommitments;
};
export type Proposal = {
  id: bigint; offer: Offer; price: bigint; maxFee: bigint; expiry: bigint; status: number;
  buyer?: Address; hash?: Hex; allowance?: bigint; gross: bigint; fee: bigint;
};

type StoredOffer = { seller: Address; expiry: bigint; asset: Address; quantity: bigint; askPrice: bigint };
type StoredProposal = { buyer: Address; expiry: bigint; offerId: bigint; price: bigint; maxFee: bigint };
export const orderStatus = ['Inexistente', 'Aberta', 'Cancelada', 'Vencida', 'Executada', 'Encerrada pela oferta'];
export const open = 1;
export const cancelled = 2;
export const executed = 4;
const pageSize = 8n;
export const referenceBlockWindow = 2_000n;

export const marketContract = () => ({ address: addresses.SecondaryMarket!, abi: abis.market });

export async function marketReferences(rpc: Clients['rpc']) {
  const toBlock = await rpc.getBlockNumber();
  const fromBlock = toBlock >= referenceBlockWindow ? toBlock - referenceBlockWindow + 1n : 0n;
  const logs = await rpc.getContractEvents({
    ...marketContract(), eventName: 'Settled', fromBlock, toBlock, strict: true,
  });
  const prices: Partial<Record<TradedCurrency, { price: bigint; block: bigint; index: number }>> = {};
  for (const log of logs) {
    const { asset, price } = log.args as { asset: Address; price: bigint };
    const currency = tradedCurrencies.find((name) => addresses[name]?.toLowerCase() === asset.toLowerCase());
    if (!currency) continue;
    const previous = prices[currency];
    if (!previous || log.blockNumber > previous.block || (log.blockNumber === previous.block && log.logIndex > previous.index)) {
      prices[currency] = { price, block: log.blockNumber, index: log.logIndex };
    }
  }
  return prices;
}

function ids(count: bigint, page: bigint) {
  const latest = count - page * pageSize;
  return Array.from({ length: Number(latest > pageSize ? pageSize : latest < 0n ? 0n : latest) },
    (_, index) => latest - BigInt(index));
}

export async function marketData(rpc: Clients['rpc'], account: Address | undefined, offerPage: bigint, proposalPage: bigint) {
  const block = await rpc.getBlockNumber();
  const contract = marketContract();
  const [offerCount, proposalCount, feeBps, maxTtl, paymentToken, { timestamp }, listing] = await Promise.all([
    read<bigint>(rpc, { ...contract, functionName: 'offerCount' }, block),
    read<bigint>(rpc, { ...contract, functionName: 'proposalCount' }, block),
    read<number>(rpc, { ...contract, functionName: 'feeBps' }, block),
    read<bigint>(rpc, { ...contract, functionName: 'MAX_TTL' }, block),
    read<Address>(rpc, { ...contract, functionName: 'paymentToken' }, block),
    rpc.getBlock({ blockNumber: block }),
    Promise.all(tradedCurrencies.map(async (currency) => {
      const address = addresses[currency];
      if (!address || !await read<boolean>(rpc, { ...contract, functionName: 'isListed', args: [address] }, block)) {
        return undefined;
      }
      const commitments = await read<ProposalCommitments>(rpc, {
        ...contract, functionName: 'proposalCommitments', args: [address],
      }, block);
      return { currency, commitments };
    })),
  ]);
  const offersById = new Map<bigint, Promise<Offer | undefined>>();
  async function loadOffer(id: bigint): Promise<Offer | undefined> {
    const args = [id];
    const [[stored, status], hash] = await Promise.all([
      read<readonly [StoredOffer, number]>(rpc, { ...contract, functionName: 'getOffer', args }, block),
      read<Hex>(rpc, { ...contract, functionName: 'offerHash', args }, block),
    ]);
    const currency = tradedCurrencies.find((name) => addresses[name]?.toLowerCase() === stored.asset.toLowerCase());
    if (!currency || !status) return undefined;
    const own = account?.toLowerCase() === stored.seller.toLowerCase();
    const allowance = own && status === open ? await read<bigint>(rpc, {
      address: stored.asset, abi: abis.currency, functionName: 'allowance', args: [account, contract.address],
    }, block) : undefined;
    return { id, currency, quantity: stored.quantity, ask: stored.askPrice, expiry: stored.expiry,
      seller: stored.seller, token: stored.asset, status, hash, allowance,
      commitments: listing.find((row) => row?.currency === currency)?.commitments };
  }
  function getOffer(id: bigint) {
    const cached = offersById.get(id);
    if (cached) return cached;
    const task = loadOffer(id);
    offersById.set(id, task);
    return task;
  }
  async function getProposal(id: bigint): Promise<Proposal | undefined> {
    const args = [id];
    const [[stored, status], hash, [gross, fee]] = await Promise.all([
      read<readonly [StoredProposal, number]>(rpc, { ...contract, functionName: 'getProposal', args }, block),
      read<Hex>(rpc, { ...contract, functionName: 'termsHash', args }, block),
      read<readonly [bigint, bigint]>(rpc, { ...contract, functionName: 'quote', args }, block),
    ]);
    const offer = await getOffer(stored.offerId);
    if (!offer) return undefined;
    const own = account?.toLowerCase() === stored.buyer.toLowerCase();
    const allowance = own && status === open ? await read<bigint>(rpc, {
      address: paymentToken, abi: abis.currency, functionName: 'allowance', args: [account, contract.address],
    }, block) : undefined;
    return { id, offer, price: stored.price, maxFee: stored.maxFee, expiry: stored.expiry, status,
      buyer: stored.buyer, hash, gross, fee, allowance };
  }
  const [offers, proposals] = await Promise.all([
    Promise.all(ids(offerCount, offerPage).map(getOffer)),
    Promise.all(ids(proposalCount, proposalPage).map(getProposal)),
  ]);
  return {
    offers: offers.filter((row) => row !== undefined), proposals: proposals.filter((row) => row !== undefined),
    hasOlderOffers: offerCount > (offerPage + 1n) * pageSize, hasOlderProposals: proposalCount > (proposalPage + 1n) * pageSize,
    feeBps: BigInt(feeBps), maxTtl, timestamp, paymentToken, listed: listing.flatMap((row) => row ? [row.currency] : []),
  };
}

export function comparison(gross: bigint, fee: bigint, direct?: bigint, redemption?: bigint) {
  const total = gross + fee;
  return {
    total, buyer: direct === undefined ? undefined : direct - total,
    seller: redemption === undefined ? undefined : gross - redemption,
  };
}

export function proposalAmounts(quantity: bigint, price: bigint, feeBps: bigint) {
  const gross = (quantity * price + 99n) / 100n;
  const fee = (gross * feeBps + 9_999n) / 10_000n;
  return { gross, fee };
}

export function effectiveFeeTooHigh(gross: bigint, fee: bigint) {
  return fee * 10_000n > gross * 200n;
}
