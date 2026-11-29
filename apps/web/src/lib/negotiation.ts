// Cliente da mesa de negociação (POST /agente/negociacao). A API devolve NDJSON: um evento "mesa",
// um evento por lance e um "resultado". Os agentes só negociam; nada aqui assina ou envia transações.

export type Side = 'vendedor' | 'comprador';
export type Style = 'firme' | 'equilibrado' | 'flexivel';
export type Leg = { perna: 'ATIVO' | 'PAGAMENTO' | 'TARIFA'; passa: boolean; motivo: number; titulo?: string; acao?: string };

export type NegotiationRequest = {
  moeda: 'EUR' | 'USD' | 'GBP'; unidades: number;
  teto_comprador_centavos: number; piso_vendedor_centavos: number;
  estilo_comprador: Style; estilo_vendedor: Style;
  carteira_comprador?: string; carteira_vendedor?: string;
};

export type TableEvent = {
  tipo: 'mesa'; moeda: string; unidades: number; fee_bps: number; teto_comprador_brl: string;
  piso_vendedor_brl: string; ia: boolean; lances_maximos: number; avisos: string[]; mercado_pausado: boolean;
};

export type BidEvent = {
  tipo: 'lance'; rodada: number; lado: Side; acao: 'propor' | 'aceitar' | 'desistir';
  preco_centavos: number | null; preco_brl: string | null; mensagem: string; origem: 'ia' | 'regra'; ajuste: string | null;
};

export type ResultEvent = {
  tipo: 'resultado'; acordo: boolean; modo: 'ia' | 'regra' | 'misto'; falhas_ia: string[]; lances: number;
  ajustes_do_servidor: number;
  faixa: { min_centavos: number; max_centavos: number; min_brl: string; max_brl: string } | null;
  nash: { preco_centavos: number; preco_brl: string } | null;
  limites: { preco_min_vendedor_brl: string; preco_max_comprador_brl: string };
  motivo?: string; preco_centavos?: number; preco_brl?: string; bruto_brl?: string; tarifa_brl?: string;
  total_comprador_brl?: string; vendedor_recebe_brl?: string; folga_comprador_brl?: string;
  folga_vendedor_brl?: string; compra_direta_brl?: string; economia_vs_direto_brl?: string; resgate_brl?: string;
  ganho_vs_resgate_brl?: string; distancia_nash_brl?: string | null; oferta_existente?: number | null;
  pernas?: Leg[] | null; elegivel?: boolean | null; aviso_pernas?: string; passos?: string[];
};

export type NegotiationEvent = TableEvent | BidEvent | ResultEvent;
export type Failure = { titulo: string; mensagem: string };

export const legLabel: Record<Leg['perna'], string> = {
  ATIVO: 'Entrega da moeda (vendedor → comprador)',
  PAGAMENTO: 'Pagamento em BRL (comprador → vendedor)',
  TARIFA: 'Tarifa (comprador → tesouraria)',
};

/** "585.00" → "R$ 585,00". Valores fora do formato aparecem como vieram, sem conversão. */
export function money(value: string) {
  return /^-?\d+\.\d{2}$/.test(value)
    ? Number(value).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
    : value;
}

/** "600,00" ou "600.5" → 60050 centavos; texto inválido → undefined. */
export function toCents(value: string): number | undefined {
  const clean = value.trim().replace(/\s|R\$/g, '');
  const normalized = clean.includes(',') ? clean.replace(/\./g, '').replace(',', '.') : clean;
  if (!/^\d+(\.\d{1,2})?$/.test(normalized)) return undefined;
  return Math.round(Number(normalized) * 100);
}

function isEvent(value: unknown): value is NegotiationEvent {
  if (value === null || typeof value !== 'object') return false;
  const v = value as Record<string, unknown>;
  if (v.tipo === 'mesa') return typeof v.fee_bps === 'number' && Array.isArray(v.avisos);
  if (v.tipo === 'lance') return (v.lado === 'vendedor' || v.lado === 'comprador')
    && ['propor', 'aceitar', 'desistir'].includes(v.acao as string) && typeof v.mensagem === 'string';
  if (v.tipo === 'resultado') return typeof v.acordo === 'boolean' && typeof v.modo === 'string';
  return false;
}

const failures: Record<number, string> = {
  422: 'Pedido não aceito',
  429: 'Limite de uso dos agentes atingido',
  503: 'Rede indisponível',
};

const offline: Failure = { titulo: 'Agentes fora do ar', mensagem: 'Não foi possível falar com a API agora. Tente de novo em instantes.' };

export async function negotiate(api: string, request: NegotiationRequest, onEvent: (event: NegotiationEvent) => void,
  fetcher: typeof fetch = fetch): Promise<{ result: ResultEvent } | { failure: Failure }> {
  let response: Response;
  try {
    response = await fetcher(`${api}/agente/negociacao`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request),
    });
  } catch {
    return { failure: offline };
  }
  if (!response.ok || !response.body) {
    const body: unknown = await response.json().catch(() => undefined);
    const detail = (body as { detail?: { mensagem?: unknown } } | undefined)?.detail;
    return { failure: {
      titulo: failures[response.status] ?? 'Resposta inesperada dos agentes',
      mensagem: typeof detail?.mensagem === 'string' ? detail.mensagem : 'Tente de novo em instantes.',
    } };
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let result: ResultEvent | undefined;
  const take = (line: string) => {
    if (!line.trim()) return true;
    let parsed: unknown;
    try { parsed = JSON.parse(line); } catch { return false; }
    if (!isEvent(parsed)) return false;
    if (parsed.tipo === 'resultado') result = parsed;
    onEvent(parsed);
    return true;
  };
  try {
    for (;;) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split('\n');
      buffer = lines.pop() ?? '';
      for (const line of lines) if (!take(line)) return { failure: { titulo: 'Resposta inesperada dos agentes', mensagem: 'A negociação veio fora do formato.' } };
      if (done) break;
    }
    if (buffer && !take(buffer)) return { failure: { titulo: 'Resposta inesperada dos agentes', mensagem: 'A negociação veio fora do formato.' } };
  } catch {
    return { failure: { titulo: 'Negociação interrompida', mensagem: 'A conexão caiu no meio da negociação. Tente de novo.' } };
  }
  return result ? { result } : { failure: { titulo: 'Negociação interrompida', mensagem: 'A API encerrou antes do resultado. Tente de novo.' } };
}
