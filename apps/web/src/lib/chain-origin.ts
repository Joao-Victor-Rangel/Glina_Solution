// Origem na Sepolia de um cenário do Digital Twin: o bloco, a tarifa do contrato e as ofertas de euro
// que viraram vendedores na rodada. Vai pelo link até o Escritório e fica no mandato de intenção e na
// ficha, para quem baixar a ficha conferir no contrato qual estado alimentou o cenário.

import snapshot from '../data/sepolia-estado.json';

export type ChainOrigin = {
  fonte: 'ao_vivo' | 'registro'; bloco: number; tarifaBps: number;
  ofertas: { id: string; unidades: number; preco: number }[];
};

export const SEPOLIA_CHAIN_ID = 11155111;
export const marketAddress = snapshot.mercado;
const MAX_OFFERS = 8;
const OFFER = /^(\d{1,10}):(\d{1,7}(?:\.\d{1,2})?):(\d{1,7})$/;

/** Parâmetros do link do Twin para o Escritório. */
export function originQuery(origin: ChainOrigin) {
  return {
    fonte: origin.fonte, bloco: String(origin.bloco), tarifa_rede: String(origin.tarifaBps),
    ofertas: origin.ofertas.map((o) => `${o.id}:${o.unidades}:${o.preco}`).join(','),
  };
}

/** Lê a origem do link; qualquer campo fora do formato descarta a origem inteira (o cenário fica sintético). */
export function parseOrigin(query: Record<string, string | string[] | undefined>): ChainOrigin | undefined {
  const one = (value: string | string[] | undefined) => (typeof value === 'string' ? value : undefined);
  const fonte = one(query.fonte);
  const bloco = one(query.bloco);
  const tarifa = one(query.tarifa_rede);
  const ofertas = one(query.ofertas) ?? '';
  if ((fonte !== 'ao_vivo' && fonte !== 'registro') || !bloco || !/^\d{1,10}$/.test(bloco) || !tarifa || !/^\d{1,5}$/.test(tarifa)) return undefined;
  if (Number(bloco) === 0 || Number(tarifa) > 10_000) return undefined;
  const parts = ofertas ? ofertas.split(',') : [];
  if (parts.length > MAX_OFFERS) return undefined;
  const list: ChainOrigin['ofertas'] = [];
  for (const part of parts) {
    const match = OFFER.exec(part);
    if (!match || list.some((o) => o.id === match[1])) return undefined;
    const unidades = Number(match[2]);
    const preco = Number(match[3]);
    if (unidades <= 0 || preco <= 0) return undefined;
    list.push({ id: match[1], unidades, preco });
  }
  return { fonte, bloco: Number(bloco), tarifaBps: Number(tarifa), ofertas: list };
}

/** Como a origem entra no mandato de intenção e na ficha (null quando o cenário é só sintético). */
export function originRecord(origin?: ChainOrigin) {
  if (!origin) return null;
  return {
    rede: 'sepolia', chain_id: SEPOLIA_CHAIN_ID, contrato_mercado: marketAddress, bloco: origin.bloco,
    fonte: origin.fonte === 'ao_vivo' ? 'lido ao vivo pelo RPC público' : 'registro do deploy',
    tarifa_contrato_bps: origin.tarifaBps,
    ofertas_eur: origin.ofertas.map((o) => ({ id: o.id, unidades: o.unidades, preco_centavos: o.preco })),
    como_verificar: `No contrato do mercado, no bloco ${origin.bloco}: feeBps() deve dar ${origin.tarifaBps}, e getOffer(id) de cada oferta deve `
      + 'estar aberta, com quantidade (em centésimos) e preço pedido (em centavos) iguais aos registrados aqui.',
  };
}
