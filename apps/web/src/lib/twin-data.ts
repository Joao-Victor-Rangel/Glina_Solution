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

const grouped = (value: number, digits = 0) =>
  Math.abs(value).toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits });
export const money = (value: number, digits = 0) => `${value < 0 ? '−' : ''}R$ ${grouped(value, digits)}`;
export const signedMoney = (value: number, digits = 0) => `${value < 0 ? '−' : '+'}R$ ${grouped(value, digits)}`;
export const euros = (value: number) => `€ ${grouped(value)}`;
export const tariff = (bps: number) => `${(bps / 100).toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`;
