import data from '../data/twin-v2.json';

export const twin = data;
export type GradePoint = (typeof data.grade)[number];

/** Valor presente de R$ 1 por ciclo mantido, com retenção `rho` (mesma conta do experimento v2). */
export function annuity(rho: number, discount = data.anuidade.desconto, horizon = data.anuidade.horizonte) {
  const r = rho / (1 + discount);
  let sum = 0;
  for (let k = 1; k <= horizon; k += 1) sum += r ** k;
  return sum;
}

/** Diferença de margem + valor futuro dos novos clientes atendidos, contra A. */
export const withValue = (point: GradePoint, perCycle: number, rho: number) =>
  point.margem + point.atendidos * perCycle * annuity(rho);

/** R$ por ciclo que cada novo cliente atendido precisa render para empatar com A. */
export const breakEven = (point: GradePoint, rho: number) => -point.margem / (point.atendidos * annuity(rho));

export type Goal = 'margem' | 'valor' | 'total' | 'utilidade' | 'volume';
/** O que otimizar na grade de tarifas (cenário V2 para o valor de novos clientes). */
export const GOALS: Record<Goal, { label: string; value: (p: GradePoint) => number }> = {
  margem: { label: 'Margem da Glina', value: (p) => p.margem },
  valor: { label: 'Margem + valor dos novos clientes', value: (p) => withValue(p, 15, 0.7) },
  total: { label: 'Margem + ganho dos clientes', value: (p) => p.margem + p.utilidade },
  utilidade: { label: 'Ganho dos clientes', value: (p) => p.utilidade },
  volume: { label: 'Volume entre usuários', value: (p) => p.volume_p2p },
};

/**
 * Recomenda a tarifa da grade que maximiza o objetivo, exigindo que os clientes fiquem com pelo menos
 * `floor` (0 a 1) do maior ganho da grade. Na margem, que tem IC 95% publicado, devolve também as
 * tarifas que não se distinguem estatisticamente da escolhida.
 */
export function recommend(goal: Goal, floor: number) {
  const top = Math.max(...data.grade.map((p) => p.utilidade));
  const value = GOALS[goal].value;
  const allowed = data.grade.map((point, index) => ({ point, index })).filter(({ point }) => point.utilidade >= floor * top);
  const pick = (rows: typeof allowed) => rows.reduce((best, row) => (value(row.point) > value(best.point) ? row : best));
  const best = pick(allowed);
  const unconstrained = pick(data.grade.map((point, index) => ({ point, index })));
  const ties = goal === 'margem'
    ? allowed.filter(({ point }) => point.margem_ic[1] >= best.point.margem_ic[0]).map(({ point }) => point.bps)
    : null;
  return {
    ...best, binding: unconstrained.index !== best.index, unconstrained: unconstrained.point,
    ties: ties && ties.length > 1 ? [Math.min(...ties), Math.max(...ties)] as const : null, floorValue: floor * top,
  };
}

const grouped = (value: number, digits = 0) =>
  Math.abs(value).toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const money = (value: number, digits = 0) => `${value < 0 ? '−' : ''}R$ ${grouped(value, digits)}`;
export const signedMoney = (value: number, digits = 0) => `${value < 0 ? '−' : '+'}R$ ${grouped(value, digits)}`;
export const euros = (value: number) => `€ ${grouped(value)}`;
export const tariff = (bps: number) => `${(bps / 100).toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`;
