import { formatUnits, maxUint256 } from 'viem';

export function units(value: bigint, decimals = 2) {
  const [whole, fraction] = formatUnits(value, decimals).split('.');
  const sign = whole.startsWith('-') ? '−' : '';
  const grouped = BigInt(whole.replace('-', '')).toLocaleString('pt-BR');
  return sign + grouped + (decimals ? ',' + (fraction ?? '').padEnd(decimals, '0') : '');
}

export const brl = (value: bigint) => `R$ ${units(value)}`;
export const number = (value: string | number) => Number(value).toLocaleString('pt-BR', { maximumFractionDigits: 2 });

export function dateTime(seconds: bigint) {
  if (seconds <= 0n || seconds > 8_640_000_000_000n) return '—';
  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
  }).format(Number(seconds) * 1000) + ' (Brasília)';
}

export function readUnits(text: string, decimals: number, max = maxUint256): bigint | undefined {
  const value = text.trim().replace(',', '.');
  if (!/^\d{1,78}(\.\d{1,18})?$/.test(value)) return undefined;
  const [whole, fraction = ''] = value.split('.');
  if (fraction.length > decimals) return undefined;
  const result = BigInt(whole + fraction.padEnd(decimals, '0'));
  return result <= max ? result : undefined;
}
