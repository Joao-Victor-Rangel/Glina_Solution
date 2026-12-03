// Mesa de negociação com a regra determinística, no navegador. É a mesma regra e a mesma
// arbitragem de apps/api/glina_api/negociacao.py (lance_da_regra, ancora, arbitrar, rodar),
// usada quando a pessoa escolhe a regra reproduzível ou quando os agentes de IA não respondem.

import type { BidEvent, Side, Style } from './negotiation';

export type Currency = 'EUR' | 'USD' | 'GBP';
/** Referências fictícias da instituição (centavos por unidade): compra direta e resgate. */
export const DIRECT: Record<Currency, [number, number]> = { EUR: [620, 551], USD: [520, 460], GBP: [740, 660] };
export const SELLER_BIDS = 5;
export const BUYER_BIDS = 4;
/** Maior preço por unidade aceito pela mesa (PRECO_MAXIMO da API, em centavos). */
export const PRICE_MAX = 10_000_000;
const EXPONENT: Record<Style, number> = { firme: 3, equilibrado: 1, flexivel: 0.5 };

export type DeskTerms = {
  moeda: Currency; unidades: number; feeBps: number;
  teto: number; // centavos: total que o comprador aceita pagar, com tarifa
  piso: number; // centavos: valor líquido mínimo do vendedor (privado da contraparte)
  estiloComprador: Style; estiloVendedor: Style;
};

export const gross = (unidades: number, price: number) => Math.ceil((unidades * 100 * price) / 100);
export const fee = (value: number, bps: number) => Math.ceil((value * bps) / 10_000);
export const total = (t: Pick<DeskTerms, 'unidades' | 'feeBps'>, price: number) => {
  const g = gross(t.unidades, price);
  return g + fee(g, t.feeBps);
};

/** Maior preço com total dentro do teto (Mesa.preco_max_comprador): busca binária, porque o total não desce. */
export function buyerMax(t: DeskTerms) {
  let high = Math.min(Math.floor(t.teto / t.unidades), PRICE_MAX);
  if (high <= 0 || total(t, high) <= t.teto) return high;
  let low = 0; // invariante: total(high) > teto e (low === 0 ou total(low) <= teto)
  while (high - low > 1) {
    const middle = Math.floor((low + high) / 2);
    if (total(t, middle) <= t.teto) low = middle;
    else high = middle;
  }
  return low;
}
export const sellerMin = (t: DeskTerms) => Math.ceil(t.piso / t.unidades);

/** Ganho de cada lado a um preço: folga do comprador até o teto e do vendedor acima do piso. */
export const gains = (t: DeskTerms, price: number): [number, number] => [t.teto - total(t, price), gross(t.unidades, price) - t.piso];

/**
 * Preço inteiro que maximiza o produto dos ganhos (Mesa.nash da API, pesos iguais), exato em toda a faixa.
 * Só avalia a janela em volta do vértice da parábola sem arredondamento da tarifa em que um preço ainda pode
 * empatar ou vencer (a prova está em Mesa.nash). A janela usa ponto flutuante com folga de 2 centavos; o produto
 * usa BigInt, porque passa de 2^53 com tetos altos.
 */
export function nash(t: DeskTerms): number | null {
  const low = sellerMin(t);
  const high = buyerMax(t);
  if (!(low > 0 && low <= high)) return null;
  const middle = Math.floor((low + high) / 2);
  let from = low;
  let to = high;
  const slope = (t.unidades * (10_000 + t.feeBps)) / 10_000;
  if (slope > 0) {
    const vertex = (t.teto / slope + t.piso / t.unidades) / 2;
    const p0 = Math.min(Math.max(Math.round(vertex), low), high);
    const radius = Math.ceil(Math.sqrt((p0 - vertex) ** 2 + (t.unidades * high - t.piso + 1) / (slope * t.unidades))) + 2;
    from = Math.max(low, Math.floor(vertex) - radius);
    to = Math.min(high, Math.ceil(vertex) + radius);
  }
  let best: number | null = null;
  let key: [bigint, number] | null = null;
  for (let p = from; p <= to; p += 1) {
    const [buyer, seller] = gains(t, p);
    const next: [bigint, number] = [BigInt(buyer) * BigInt(seller), -Math.abs(p - middle)];
    if (key === null || next[0] > key[0] || (next[0] === key[0] && next[1] > key[1])) { best = p; key = next; }
  }
  return best;
}
const limit = (t: DeskTerms, side: Side) => (side === 'vendedor' ? sellerMin(t) : buyerMax(t));
const acceptable = (t: DeskTerms, side: Side, price: number) => (side === 'vendedor' ? price >= sellerMin(t) : price <= buyerMax(t));

function anchor(t: DeskTerms, side: Side) {
  const [buy, redeem] = DIRECT[t.moeda];
  return side === 'vendedor' ? Math.max(sellerMin(t), buy - 1, 1) : Math.max(1, Math.min(buyerMax(t), redeem + 1));
}

export function ruleBid(t: DeskTerms, side: Side, index: number, count: number) {
  const start = anchor(t, side);
  const end = limit(t, side);
  if (count <= 1) return end;
  const fraction = (index / (count - 1)) ** EXPONENT[side === 'vendedor' ? t.estiloVendedor : t.estiloComprador];
  const value = start + (end - start) * fraction;
  // Mesma direção de arredondamento da API; o epsilon evita erro de ponto flutuante em valores inteiros.
  return side === 'vendedor' ? Math.ceil(value - 1e-9) : Math.floor(value + 1e-9);
}

const brl = (cents: number) => `R$ ${(cents / 100).toFixed(2).replace('.', ',')}`;
const SPEECH = {
  propor: { vendedor: 'Posso fazer {p} por unidade.', comprador: 'Consigo pagar {p} por unidade.' },
  aceitar: { vendedor: 'Fechado em {p}.', comprador: 'Fechado em {p}.' },
  desistir: { vendedor: 'Assim não fecho; fica para outra vez.', comprador: 'Assim não fecho; obrigado.' },
} as const;

/** Lances da regra, na ordem da API: o vendedor abre e tem a última palavra. */
export function ruleBids(t: DeskTerms): BidEvent[] {
  const bids: BidEvent[] = [];
  const last: Record<Side, number | null> = { vendedor: null, comprador: null };
  const done: Record<Side, number> = { vendedor: 0, comprador: 0 };
  const counts: Record<Side, number> = { vendedor: SELLER_BIDS, comprador: BUYER_BIDS };
  const steps = SELLER_BIDS + BUYER_BIDS;
  for (let step = 0; step < steps; step += 1) {
    const side: Side = step % 2 === 0 ? 'vendedor' : 'comprador';
    const other: Side = side === 'vendedor' ? 'comprador' : 'vendedor';
    const final = step === steps - 1;
    const target = ruleBid(t, side, done[side], counts[side]);
    const theirs = last[other];
    let action: BidEvent['acao'] = 'propor';
    let price: number | null = target;
    let note: string | null = null;
    const crosses = theirs !== null && (side === 'vendedor' ? theirs >= target : theirs <= target);
    if (final) {
      if (theirs !== null && acceptable(t, side, theirs)) {
        action = 'aceitar';
        price = theirs;
        if (!crosses) note = 'última palavra: o preço da outra parte cabe no seu limite, e acordo dentro do limite vale mais que nenhum acordo';
      } else {
        action = 'desistir';
        price = null;
        note = 'última palavra: sem preço aceitável, a negociação foi encerrada';
      }
    } else if (crosses && acceptable(t, side, theirs!)) {
      action = 'aceitar';
      price = theirs;
    }
    done[side] += 1;
    bids.push({
      tipo: 'lance', rodada: done[side], lado: side, acao: action, preco_centavos: price,
      preco_brl: price === null ? null : (price / 100).toFixed(2),
      mensagem: SPEECH[action][side].replace('{p}', price === null ? '' : brl(price)), origem: 'regra', ajuste: note,
    });
    if (action !== 'propor') break;
    last[side] = price;
  }
  return bids;
}
