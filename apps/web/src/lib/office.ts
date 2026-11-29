// Escritório de câmbio: várias mesas negociam em paralelo e dividem um teto. O coordenador é
// código determinístico: reserva o total de cada acordo em centavos inteiros, recusa a reserva que
// passa do teto e informa o limite disponível para renegociar. Os agentes só negociam.

import { originRecord, parseOrigin, type ChainOrigin } from './chain-origin';
import { BUYER_BIDS, DIRECT, ruleBids, SELLER_BIDS, total, type Currency, type DeskTerms } from './desk';
import type { BidEvent, Style } from './negotiation';
import { twin } from './twin-data';

export const CURRENCIES: Currency[] = ['EUR', 'USD', 'GBP'];
export const DEFAULT_SEED = 4012;
export const DEFAULT_BPS = 100;
export type Mode = 'regra' | 'ia';
export type Order = { moeda: Currency; unidades: number };
export type Intent = { orders: Order[]; teto: number; estilo: Style; mode: Mode };
export type Scenario = { seed: number; bps: number; origem?: ChainOrigin };

export type Deal = { preco: number; bruto: number; tarifa: number; total: number };
export type DeskStatus = 'aguardando' | 'negociando' | 'acordo' | 'sem_acordo' | 'fora_do_orcamento';
export type Desk = {
  moeda: Currency; unidades: number; feeBps: number; teto: number; tentativa: number;
  status: DeskStatus; bids: BidEvent[]; history: { tentativa: number; teto: number; bids: BidEvent[]; deal?: Deal }[];
  deal?: Deal; origem?: 'ia' | 'regra' | 'misto'; nota?: string; motivo?: string;
};

export type ReservationState = 'ativa' | 'recusada' | 'liberada' | 'confirmada';
export type Reservation = {
  id: string; moeda: Currency; tentativa: number; versao: number; valor: number; estado: ReservationState; motivo?: string;
};

// ------------------------------------------------------------------ pedido

const ALIASES: Record<string, Currency> = {
  eur: 'EUR', euro: 'EUR', euros: 'EUR', usd: 'USD', dolar: 'USD', dolares: 'USD', 'dólar': 'USD', 'dólares': 'USD',
  gbp: 'GBP', libra: 'GBP', libras: 'GBP',
};

/** "Quero comprar 100 EUR e 50 USD com até R$ 830" → pedidos e teto em centavos (o que for reconhecido). */
export function parseIntent(text: string): { orders: Order[]; teto?: number } {
  const orders: Order[] = [];
  const pattern = /(\d{1,6})\s*(eur|euros?|usd|d[oó]lar(?:es)?|gbp|libras?)\b/gi;
  for (const [, amount, name] of text.matchAll(pattern)) {
    const moeda = ALIASES[name.toLowerCase()];
    const unidades = Number(amount);
    if (moeda && unidades > 0 && !orders.some((o) => o.moeda === moeda)) orders.push({ moeda, unidades });
  }
  const money = /R\$\s*([\d.]+(?:,\d{1,2})?)/i.exec(text);
  const teto = money ? Math.round(Number(money[1].replace(/\./g, '').replace(',', '.')) * 100) : undefined;
  return { orders, teto: teto && Number.isFinite(teto) ? teto : undefined };
}

export function parseScenario(query: Record<string, string | string[] | undefined>): Scenario {
  const read = (value: string | string[] | undefined) => (typeof value === 'string' && /^\d{1,10}$/.test(value) ? Number(value) : undefined);
  const seed = read(query.semente);
  const bps = read(query.bps);
  const origem = parseOrigin(query);
  return {
    seed: seed !== undefined && seed <= 0xffffffff ? seed : DEFAULT_SEED,
    bps: bps !== undefined && twin.grade.some((point) => point.bps === bps) ? bps : DEFAULT_BPS,
    ...(origem ? { origem } : {}),
  };
}

// ------------------------------------------------------------------ mesas

/** Limite inicial do agente comprador: o que custaria comprar direto na instituição. */
export const directLimit = (order: Order) => order.unidades * DIRECT[order.moeda][0];
/** Piso privado do vendedor de cada mesa: o resgate direto. Fica fora da ficha pública. */
export const sellerFloor = (order: Order) => order.unidades * DIRECT[order.moeda][1];

export function terms(order: Order, feeBps: number, teto: number, estilo: Style): DeskTerms {
  return { moeda: order.moeda, unidades: order.unidades, feeBps, teto, piso: sellerFloor(order), estiloComprador: estilo, estiloVendedor: 'equilibrado' };
}

export function ruleDeal(t: DeskTerms): { bids: BidEvent[]; deal?: Deal } {
  const bids = ruleBids(t);
  const last = bids[bids.length - 1];
  if (last?.acao !== 'aceitar' || last.preco_centavos === null) return { bids };
  return { bids, deal: dealAt(t, last.preco_centavos) };
}

export function dealAt(t: Pick<DeskTerms, 'unidades' | 'feeBps'>, preco: number): Deal {
  const all = total(t, preco);
  const bruto = Math.ceil(t.unidades * preco);
  return { preco, bruto, tarifa: all - bruto, total: all };
}

/** Menor total que ainda cabe no piso do vendedor (para escolher um teto de demonstração viável). */
const minimumTotal = (order: Order, feeBps: number) => total({ unidades: order.unidades, feeBps }, Math.ceil(sellerFloor(order) / order.unidades));

/**
 * Teto sugerido: abaixo da soma dos acordos iniciais pela regra (para o excesso aparecer) e acima
 * do mínimo viável da última mesa (para a renegociação poder fechar). Arredondado em R$ 10.
 */
export function suggestedBudget(orders: Order[], feeBps: number, estilo: Style = 'equilibrado') {
  if (!orders.length) return 0;
  const totals = orders.map((o) => ruleDeal(terms(o, feeBps, directLimit(o), estilo)).deal?.total ?? directLimit(o));
  const last = orders[orders.length - 1];
  const before = totals.slice(0, -1).reduce((a, b) => a + b, 0);
  const floor = before + minimumTotal(last, feeBps);
  const middle = before + (totals[totals.length - 1] + minimumTotal(last, feeBps)) / 2;
  let budget = Math.floor(middle / 1000) * 1000;
  if (budget < floor) budget += 1000;
  return budget;
}

export function newDesk(order: Order, feeBps: number): Desk {
  return { ...order, feeBps, teto: directLimit(order), tentativa: 1, status: 'aguardando', bids: [], history: [] };
}

// ------------------------------------------------------------------ orçamento

export const committed = (ledger: Reservation[]) =>
  ledger.filter((r) => r.estado === 'ativa' || r.estado === 'confirmada').reduce((sum, r) => sum + r.valor, 0);
export const available = (ledger: Reservation[], teto: number) => teto - committed(ledger);

/**
 * Reserva o total de um acordo. É uma operação única sobre o livro: lê o saldo e grava a reserva
 * juntos. A segunda mesa a fechar recebe o saldo já descontado e, se não couber, fica recusada.
 * A mesma mesa e tentativa não reservam duas vezes.
 */
export function reserve(ledger: Reservation[], teto: number, moeda: Currency, tentativa: number, versao: number, valor: number): Reservation[] {
  if (ledger.some((r) => r.moeda === moeda && r.tentativa === tentativa && r.versao === versao)) return ledger;
  const free = available(ledger, teto);
  const id = `R${ledger.length + 1}-${moeda}-v${versao}`;
  const fits = valor <= free;
  return [...ledger, {
    id, moeda, tentativa, versao, valor, estado: fits ? 'ativa' : 'recusada',
    motivo: fits ? undefined : `excede o saldo disponível de ${free} centavos em ${valor - free}`,
  }];
}

export const release = (ledger: Reservation[], moeda?: Currency): Reservation[] =>
  ledger.map((r) => (r.estado === 'ativa' && (!moeda || r.moeda === moeda) ? { ...r, estado: 'liberada' } : r));

export const confirm = (ledger: Reservation[]): Reservation[] =>
  ledger.map((r) => (r.estado === 'ativa' ? { ...r, estado: 'confirmada' } : r));

/** Teto para renegociar uma mesa: o teto da equipe menos o que as outras já reservaram. */
export const renegotiationLimit = (ledger: Reservation[], teto: number, moeda: Currency) =>
  teto - committed(ledger.filter((r) => r.moeda !== moeda));

/** Limite da próxima tentativa: o saldo da equipe, sem passar do custo da compra direta. */
export const nextLimit = (ledger: Reservation[], teto: number, order: Order) =>
  Math.min(renegotiationLimit(release(ledger, order.moeda), teto, order.moeda), directLimit(order));

// ------------------------------------------------------------------ equipes prontas e políticas

export type Template = { id: string; nome: string; descricao: string; orders: Order[] };
/** Equipes prontas: um clique monta as mesas (como os times-modelo de um centro de agentes). */
export const TEMPLATES: Template[] = [
  { id: 'intercambio', nome: 'Intercâmbio', descricao: 'Euro para a viagem e dólar para o curso',
    orders: [{ moeda: 'EUR', unidades: 100 }, { moeda: 'USD', unidades: 50 }] },
  { id: 'europa', nome: 'Viagem à Europa', descricao: 'Euro e libra para o roteiro',
    orders: [{ moeda: 'EUR', unidades: 200 }, { moeda: 'GBP', unidades: 100 }] },
  { id: 'importador', nome: 'Importador', descricao: 'Uma mesa só, para pagar um fornecedor',
    orders: [{ moeda: 'USD', unidades: 500 }] },
  { id: 'tres-moedas', nome: 'Três moedas', descricao: 'Uma mesa por moeda, todas ao mesmo tempo',
    orders: [{ moeda: 'EUR', unidades: 100 }, { moeda: 'USD', unidades: 50 }, { moeda: 'GBP', unidades: 50 }] },
];

/** Limites da API para os agentes de IA (apps/api/glina_api/agente.py, classe Limites). */
export const AI_LIMITS = 'no máximo 4 negociações por minuto e 30 por dia por cliente, e teto de gasto em US$ no servidor';

/** Políticas ativas da equipe: o que cada agente pode e não pode fazer. Entram no mandato de intenção. */
export function teamPolicies(intent: Intent) {
  return {
    equipe: {
      teto_centavos: intent.teto,
      quem_negocia: intent.mode === 'ia' ? 'agentes de IA, com a regra como reserva' : 'regra determinística',
      coordenador: 'código determinístico: reserva em centavos e recusa o que passa do teto',
      aprovacao: 'humana, por versão do plano',
      assinatura: 'nunca pela IA',
      gasto_ia: intent.mode === 'ia' ? AI_LIMITS : 'sem chamadas de IA',
    },
    mesas: intent.orders.map((order) => ({
      moeda: order.moeda, unidades: order.unidades, limite_inicial_centavos: directLimit(order), estilo_comprador: intent.estilo,
      lances: { vendedor: SELLER_BIDS, comprador: BUYER_BIDS }, piso_do_vendedor: 'privado, fora da equipe e da ficha',
    })),
  };
}

// ------------------------------------------------------------------ mandatos (no estilo do AP2)

/** Mandato de intenção: o pedido e as regras que a equipe precisa respeitar, registrado antes de negociar. */
export function intentMandate(intent: Intent, scenario: Scenario, criadoEm: string) {
  return {
    formato: 'glina-nexus/mandato-intencao@1',
    criado_em: criadoEm,
    cenario: { rodada: scenario.seed, tarifa_bps: scenario.bps, origem_rede: originRecord(scenario.origem) },
    pedido: { ordens: intent.orders, teto_centavos: intent.teto, estilo: intent.estilo, negociacao: intent.mode },
    politicas: teamPolicies(intent),
  };
}

/** Mandato do carrinho: os itens exatos que a pessoa aprovou, ligados ao mandato de intenção pelo hash. */
export function cartMandate(intentHash: string, teto: number, versao: number, desks: Desk[], aprovadoEm: string) {
  const itens = desks.flatMap((d) => (d.status === 'acordo' && d.deal ? [{
    moeda: d.moeda, unidades: d.unidades, preco_centavos: d.deal.preco, bruto_centavos: d.deal.bruto,
    tarifa_centavos: d.deal.tarifa, total_centavos: d.deal.total,
  }] : []));
  const soma = itens.reduce((sum, item) => sum + item.total_centavos, 0);
  return {
    formato: 'glina-nexus/mandato-carrinho@1',
    mandato_intencao_sha256: intentHash,
    versao_plano: versao,
    itens,
    total_centavos: soma,
    dentro_do_teto: soma <= teto,
    aprovado_em: aprovadoEm,
  };
}

// ------------------------------------------------------------------ ficha de execução

function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().filter((k) => (value as Record<string, unknown>)[k] !== undefined)
      .map((k) => `${JSON.stringify(k)}:${canonical((value as Record<string, unknown>)[k])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

export async function fingerprint(record: unknown) {
  const bytes = new TextEncoder().encode(canonical(record));
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

export { canonical };
