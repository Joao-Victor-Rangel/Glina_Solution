// Cliente do assistente de proposta (POST /agente/proposta). A API só lê a rede e devolve uma
// proposta refeita a partir dela; nada aqui assina ou envia transações.

export type AgentLeg = { perna: 'ATIVO' | 'PAGAMENTO' | 'TARIFA'; passa: boolean; motivo: number; titulo?: string; acao?: string };

export type AgentProposal = {
  oferta_id: number; moeda: string; quantidade: string; preco_brl: string; preco_centavos: number;
  bruto_brl: string; tarifa_brl: string; total_comprador_brl: string; compra_direta_brl: string;
  economia_comprador_brl: string; vendedor_recebe_brl: string; vendedor_ganha_vs_resgate_brl: string;
  pernas: AgentLeg[] | null; elegivel: boolean | null; passos: string[];
};

export type AgentAnswer = {
  avisos: string[]; ofertas_abertas: number; mercado_pausado: boolean; modo: 'ia' | 'deterministico';
  proposta: AgentProposal | null; divergencias: string[]; explicacao: string;
};

export type AgentFailure = { titulo: string; mensagem: string };

export const legLabel: Record<AgentLeg['perna'], string> = {
  ATIVO: 'Entrega da moeda (vendedor → você)',
  PAGAMENTO: 'Pagamento em BRL (você → vendedor)',
  TARIFA: 'Tarifa (você → tesouraria)',
};

/** "585.00" → "R$ 585,00". Valores fora do formato aparecem como vieram, sem conversão. */
export function money(value: string) {
  return /^-?\d+\.\d{2}$/.test(value)
    ? Number(value).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
    : value;
}

function isAnswer(value: unknown): value is AgentAnswer {
  if (value === null || typeof value !== 'object') return false;
  const v = value as Record<string, unknown>;
  return (v.modo === 'ia' || v.modo === 'deterministico') && Array.isArray(v.avisos) && Array.isArray(v.divergencias)
    && typeof v.explicacao === 'string' && (v.proposta === null || typeof v.proposta === 'object');
}

const failures: Record<number, string> = {
  422: 'Pedido não aceito',
  429: 'Limite de uso do assistente atingido',
  503: 'Rede indisponível',
};

export async function askAgent(api: string, objetivo: string, carteira: string | undefined,
  fetcher: typeof fetch = fetch): Promise<{ answer: AgentAnswer } | { failure: AgentFailure }> {
  let response: Response;
  try {
    response = await fetcher(`${api}/agente/proposta`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(carteira ? { objetivo, carteira } : { objetivo }),
    });
  } catch {
    return { failure: { titulo: 'Assistente fora do ar', mensagem: 'Não foi possível falar com a API agora. Tente de novo em instantes.' } };
  }
  const body: unknown = await response.json().catch(() => undefined);
  if (response.ok && isAnswer(body)) return { answer: body };
  const detail = (body as { detail?: { mensagem?: unknown } } | undefined)?.detail;
  return { failure: {
    titulo: failures[response.status] ?? 'Resposta inesperada do assistente',
    mensagem: typeof detail?.mensagem === 'string' ? detail.mensagem : 'Tente de novo em instantes.',
  } };
}
