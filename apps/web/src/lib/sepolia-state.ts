// Estado do mercado na Sepolia para o Digital Twin: tarifa do contrato e ofertas abertas.
// Lê ao vivo por um RPC público (só leitura, sem carteira) e cai no registro do deploy se não responder.

import { createPublicClient, getAddress, http, type Address } from 'viem';
import { chain } from '../config';
import snapshot from '../data/sepolia-estado.json';
import type { ChainOrigin } from './chain-origin';
import { abis } from './contracts';

export type ChainCurrency = 'EUR' | 'USD' | 'GBP';
export type ChainOffer = { id: string; moeda: ChainCurrency; unidades: number; preco: number; expira: number };
export type ChainState = {
  fonte: 'ao_vivo' | 'registro'; bloco: number; tarifaBps: number; mercado: Address; ofertas: ChainOffer[];
  ultimoNegocio: { moeda: string; unidades: number; preco: number; bloco: number } | null; aviso?: string;
};

/**
 * RPC público da Sepolia, sem chave (a web não recebe URL de RPC por variável de ambiente). Só é
 * chamado quando a pessoa liga “Começar do estado da Sepolia” no Digital Twin.
 */
export const rpcUrl = 'https://ethereum-sepolia-rpc.publicnode.com';
export const rpcHost = new URL(rpcUrl).host;

const currencyOf = (asset: string) =>
  (Object.entries(snapshot.moedas) as [ChainCurrency, string][]).find(([, address]) => address.toLowerCase() === asset.toLowerCase())?.[0];

export const recordedState: ChainState = {
  fonte: 'registro', bloco: snapshot.bloco, tarifaBps: snapshot.tarifa_bps, mercado: getAddress(snapshot.mercado),
  ofertas: snapshot.ofertas.map((o) => ({ id: o.id, moeda: o.moeda as ChainCurrency, unidades: o.unidades, preco: o.preco_centavos, expira: o.expira })),
  ultimoNegocio: snapshot.ultimo_negocio && {
    moeda: snapshot.ultimo_negocio.moeda, unidades: snapshot.ultimo_negocio.unidades,
    preco: snapshot.ultimo_negocio.preco_centavos, bloco: snapshot.ultimo_negocio.bloco,
  },
};

type StoredOffer = { seller: Address; asset: Address; quantity: bigint; askPrice: bigint; expiry: bigint };
const OPEN = 1;
const LATEST = 8n;

/** Lê tarifa e as últimas ofertas abertas direto do contrato do mercado, num único bloco. */
export async function readLiveState(url = rpcUrl): Promise<ChainState> {
  const market = recordedState.mercado;
  const rpc = createPublicClient({ chain, transport: http(url, { timeout: 8_000, retryCount: 0 }) });
  const contract = { address: market, abi: abis.market } as const;
  const block = await rpc.getBlock();
  const blockNumber = block.number;
  const [count, fee] = await Promise.all([
    rpc.readContract({ ...contract, functionName: 'offerCount', blockNumber }) as Promise<bigint>,
    rpc.readContract({ ...contract, functionName: 'feeBps', blockNumber }) as Promise<number | bigint>,
  ]);
  const ids = Array.from({ length: Number(count < LATEST ? count : LATEST) }, (_, i) => count - BigInt(i));
  const rows = await Promise.all(ids.map(async (id) => {
    const [stored, status] = await rpc.readContract({ ...contract, functionName: 'getOffer', args: [id], blockNumber }) as readonly [StoredOffer, number];
    const moeda = currencyOf(stored.asset);
    if (Number(status) !== OPEN || !moeda || stored.expiry <= block.timestamp) return [];
    return [{ id: id.toString(), moeda, unidades: Number(stored.quantity) / 100, preco: Number(stored.askPrice), expira: Number(stored.expiry) }];
  }));
  return {
    fonte: 'ao_vivo', bloco: Number(blockNumber), tarifaBps: Number(fee), mercado: market,
    ofertas: rows.flat().reverse(), ultimoNegocio: recordedState.ultimoNegocio,
  };
}

/** A origem que o Escritório registra: só as ofertas de euro, que são as que entram no gêmeo. */
export function chainOrigin(state: ChainState): ChainOrigin {
  return {
    fonte: state.fonte, bloco: state.bloco, tarifaBps: state.tarifaBps,
    ofertas: state.ofertas.filter((o) => o.moeda === 'EUR').map((o) => ({ id: o.id, unidades: o.unidades, preco: o.preco })),
  };
}

/** Vendedores do gêmeo a partir da origem registrada no link. */
export function originSellers(origin: ChainOrigin) {
  return realSellers({ ofertas: origin.ofertas.map((o) => ({ ...o, moeda: 'EUR' as const })) });
}

/** Ofertas de euro viram vendedores do gêmeo, em lotes de 100, 30 e 10 € (os lotes do modelo). */
export function realSellers(state: { ofertas: Pick<ChainOffer, 'id' | 'moeda' | 'unidades' | 'preco'>[] }) {
  const sellers: { lot: number; reserve: number; label: string }[] = [];
  for (const offer of state.ofertas.filter((o) => o.moeda === 'EUR')) {
    let left = Math.floor(offer.unidades);
    for (const lot of [100, 30, 10]) {
      while (left >= lot) {
        sellers.push({ lot, reserve: (lot * offer.preco) / 100, label: `#${offer.id}` });
        left -= lot;
      }
    }
  }
  return sellers;
}
