// Réplica de bolso do Digital Twin para animação no navegador.
// Segue as regras do modelo em Python (economics/glina_econ/twin/simulacao.py) de forma
// simplificada: mesmas chegadas, lotes, spreads, multa, paciência e casamento por lote.
// Serve para ver o mecanismo. Os números oficiais vêm do experimento em Python.

export type Side = 'compra' | 'venda';
export type Outcome = 'p2p' | 'direto' | 'saida';
export type Policy = { p2p: boolean; bps: number };

export type Agent = {
  id: number;
  side: Side;
  potential: boolean; // potencial novo cliente (só entra se houver negociação entre usuários)
  real?: string; // oferta real da Sepolia que este vendedor representa (ex.: "#2")
  lot: number;
  arrive: number;
  resolve: number;
  outcome: Outcome;
  partner?: number;
  margin: number; // R$ para a instituição
  benefit: number; // R$ de benefício do próprio usuário
};

export type Totals = { margin: number; benefit: number; volumeP2P: number; newServed: number; trades: number; direct: number; exits: number };

export const PERIODS = 20;
const LOTS = [10, 30, 100];
const SPREAD = 1 / 30;
const PENALTY = 0.05;
const PREF_MAX = 0.008;
const WAIT_MAX = 0.002;
const COST_DIRECT = 1.5;
const COST_P2P = 0.75;
const VOLATILITY = 0.012;
const HORIZON_MAX = 6;
export const PATIENCE_MAX = 3;

function generator(seed: number) {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

type Random = ReturnType<typeof generator>;
const uniform = (random: Random, low: number, high: number) => low + (high - low) * random();
const integer = (random: Random, low: number, high: number) => low + Math.floor(random() * (high - low + 1));

function poisson(random: Random, rate: number) {
  const limit = Math.exp(-rate);
  let k = 0;
  let p = random();
  while (p > limit) { k += 1; p *= random(); }
  return k;
}

function gaussian(random: Random) {
  return Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
}

type Person = {
  id: number; side: Side; potential: boolean; real?: string; lot: number; arrive: number;
  horizon: number; patience: number; reserve: number; preference: number; waitCost: number;
};

export type Population = { fx: number[]; people: Person[] };

const buyDirect = (lot: number, fx: number) => lot * fx * (1 + SPREAD);
const redeemDirect = (lot: number, fx: number, early: boolean) => lot * fx * (1 - SPREAD) * (early ? 1 - PENALTY : 1);

/** Vendedor que já está no livro no início: lote, preço mínimo total em R$ e a oferta real de origem. */
export type RealSeller = { lot: number; reserve: number; label: string };

/**
 * Mesma semente gera a mesma população, qualquer que seja a regra. Ofertas reais entram depois do
 * sorteio, no período 0 e com a paciência máxima: os clientes sorteados não mudam.
 */
export function population(seed: number, real: RealSeller[] = []): Population {
  const random = generator(seed);
  const fx = [6];
  for (let t = 1; t < PERIODS + PATIENCE_MAX; t += 1) {
    fx.push(fx[t - 1] * Math.exp(VOLATILITY * gaussian(random) - VOLATILITY ** 2 / 2));
  }
  const people: Person[] = [];
  const flows: [number, Side, boolean][] = [[5, 'compra', false], [5, 'venda', false], [4, 'compra', true]];
  for (let t = 0; t < PERIODS; t += 1) {
    for (const [rate, side, potential] of flows) {
      const count = poisson(random, rate);
      for (let i = 0; i < count; i += 1) {
        const lot = LOTS[integer(random, 0, LOTS.length - 1)];
        const horizon = integer(random, 1, HORIZON_MAX);
        let patience = integer(random, 0, PATIENCE_MAX);
        let reserve: number;
        if (side === 'compra') {
          patience = Math.min(patience, horizon);
          reserve = buyDirect(lot, fx[t]) * (1 + (potential ? uniform(random, -0.05, 0.08) : uniform(random, 0.03, 0.12)));
        } else {
          reserve = redeemDirect(lot, fx[t], true) * (1 - uniform(random, 0.03, 0.12));
        }
        people.push({
          id: people.length, side, potential, lot, arrive: t, horizon, patience, reserve,
          preference: uniform(random, 0, PREF_MAX), waitCost: lot * fx[t] * uniform(random, 0, WAIT_MAX),
        });
      }
    }
  }
  for (const seller of real) {
    people.push({
      id: people.length, side: 'venda', potential: false, real: seller.label, lot: seller.lot, arrive: 0,
      horizon: HORIZON_MAX, patience: PATIENCE_MAX, reserve: seller.reserve, preference: 0, waitCost: 0,
    });
  }
  return { fx, people };
}

function fallback(person: Person, t: number, fx: number): Omit<Agent, keyof Person | 'arrive'> & { resolve: number } {
  const wait = person.waitCost * (t - person.arrive);
  const mid = person.lot * fx;
  if (person.side === 'compra') {
    const cost = buyDirect(person.lot, fx);
    if (person.reserve < cost) return { resolve: t, outcome: 'saida', margin: 0, benefit: 0 };
    return { resolve: t, outcome: 'direto', margin: cost - mid - COST_DIRECT, benefit: person.reserve - cost - wait };
  }
  const value = redeemDirect(person.lot, fx, t - person.arrive < person.horizon);
  if (value < person.reserve) return { resolve: t, outcome: 'saida', margin: 0, benefit: 0 };
  return { resolve: t, outcome: 'direto', margin: mid - value - COST_DIRECT, benefit: value - person.reserve - wait };
}

const toAgent = (person: Person, result: ReturnType<typeof fallback> & { partner?: number }): Agent => ({
  id: person.id, side: person.side, potential: person.potential, lot: person.lot, arrive: person.arrive,
  ...(person.real ? { real: person.real } : {}), ...result,
});

export function simulate({ fx, people }: Population, policy: Policy): Agent[] {
  const agents: Agent[] = [];
  if (!policy.p2p) {
    for (const person of people) {
      // Sem negociação entre usuários, o potencial novo cliente não encontra preço e não entra.
      if (person.potential) agents.push(toAgent(person, { resolve: person.arrive, outcome: 'saida', margin: 0, benefit: 0 }));
      else agents.push(toAgent(person, fallback(person, person.arrive, fx[person.arrive])));
    }
    return agents;
  }
  const rate = policy.bps / 10000;
  let pending: Person[] = [];
  for (let t = 0; t < PERIODS + PATIENCE_MAX; t += 1) {
    const x = fx[t];
    pending.push(...people.filter((person) => person.arrive === t));
    const matched = new Set<number>();
    for (const lot of LOTS) {
      const quote = (person: Person) => {
        const preference = person.preference * person.lot * x;
        if (person.side === 'compra') {
          const ceiling = person.potential ? person.reserve : Math.min(person.reserve, buyDirect(lot, x));
          return ceiling - preference - lot * x * rate;
        }
        return Math.max(person.reserve, redeemDirect(lot, x, t - person.arrive < person.horizon)) + preference;
      };
      const buyers = pending.filter((p) => p.side === 'compra' && p.lot === lot).map((p) => ({ p, q: quote(p) })).sort((a, b) => b.q - a.q);
      const sellers = pending.filter((p) => p.side === 'venda' && p.lot === lot).map((p) => ({ p, q: quote(p) })).sort((a, b) => a.q - b.q);
      for (let i = 0; i < Math.min(buyers.length, sellers.length); i += 1) {
        const buyer = buyers[i];
        const seller = sellers[i];
        if (buyer.q - seller.q < 0.02) break;
        const price = seller.q + (buyer.q - seller.q) / 2;
        const fee = lot * x * rate;
        matched.add(buyer.p.id).add(seller.p.id);
        agents.push(toAgent(buyer.p, {
          resolve: t, outcome: 'p2p', partner: seller.p.id, margin: fee - COST_P2P,
          benefit: buyer.p.reserve - price - fee - buyer.p.waitCost * (t - buyer.p.arrive),
        }));
        agents.push(toAgent(seller.p, {
          resolve: t, outcome: 'p2p', partner: buyer.p.id, margin: 0,
          benefit: price - seller.p.reserve - seller.p.waitCost * (t - seller.p.arrive),
        }));
      }
    }
    const next: Person[] = [];
    for (const person of pending) {
      if (matched.has(person.id)) continue;
      if (t >= person.arrive + person.patience) agents.push(toAgent(person, fallback(person, t, x)));
      else next.push(person);
    }
    pending = next;
  }
  return agents.sort((a, b) => a.id - b.id);
}

/** Totais das ordens já resolvidas até o período `until` (inclusive). */
export function totals(agents: Agent[], until = Infinity): Totals {
  const sum: Totals = { margin: 0, benefit: 0, volumeP2P: 0, newServed: 0, trades: 0, direct: 0, exits: 0 };
  for (const agent of agents) {
    if (agent.resolve > until) continue;
    sum.margin += agent.margin;
    sum.benefit += agent.benefit;
    if (agent.outcome === 'p2p') {
      if (agent.side === 'compra') { sum.volumeP2P += agent.lot; sum.trades += 1; }
    } else if (agent.outcome === 'direto') sum.direct += 1;
    else sum.exits += 1;
    if (agent.potential && agent.outcome !== 'saida') sum.newServed += 1;
  }
  return sum;
}
