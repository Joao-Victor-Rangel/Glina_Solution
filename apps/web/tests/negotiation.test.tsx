import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { money, negotiate, toCents, type NegotiationEvent, type NegotiationRequest } from '../src/lib/negotiation';

const table = {
  tipo: 'mesa', moeda: 'EUR', unidades: 100, fee_bps: 100, teto_comprador_brl: '600.00', piso_vendedor_brl: '560.00',
  ia: true, lances_maximos: 9, avisos: ['Os agentes só negociam.'], mercado_pausado: false,
};
const bids = [
  { tipo: 'lance', rodada: 1, lado: 'vendedor', acao: 'propor', preco_centavos: 610, preco_brl: '6.10',
    mensagem: 'Começo em 6,10.', origem: 'ia', ajuste: null },
  { tipo: 'lance', rodada: 1, lado: 'comprador', acao: 'propor', preco_centavos: 560, preco_brl: '5.60',
    mensagem: 'Pago 5,60.', origem: 'ia', ajuste: 'lance além do seu limite; o servidor ajustou para o limite' },
  { tipo: 'lance', rodada: 2, lado: 'vendedor', acao: 'aceitar', preco_centavos: 577, preco_brl: '5.77',
    mensagem: 'Fechado.', origem: 'ia', ajuste: null },
];
const result = {
  tipo: 'resultado', acordo: true, modo: 'ia', falhas_ia: [], lances: 3, ajustes_do_servidor: 1,
  faixa: { min_centavos: 560, max_centavos: 594, min_brl: '5.60', max_brl: '5.94' },
  nash: { preco_centavos: 577, preco_brl: '5.77' },
  limites: { preco_min_vendedor_brl: '5.60', preco_max_comprador_brl: '5.94' },
  preco_centavos: 577, preco_brl: '5.77', bruto_brl: '577.00', tarifa_brl: '5.77', total_comprador_brl: '582.77',
  vendedor_recebe_brl: '577.00', folga_comprador_brl: '17.23', folga_vendedor_brl: '17.00',
  compra_direta_brl: '620.00', economia_vs_direto_brl: '37.23', resgate_brl: '551.00', ganho_vs_resgate_brl: '26.00',
  distancia_nash_brl: '0.00', oferta_existente: null,
  pernas: [{ perna: 'ATIVO', passa: true, motivo: 0 },
    { perna: 'PAGAMENTO', passa: false, motivo: 12, titulo: 'Falta autorizar o pagamento', acao: 'Aprove o mercado.' }],
  elegivel: false, passos: ['Vendedor: publique a oferta.', 'Comprador: envie a proposta.', 'Vendedor: aceite.'],
};

/** NDJSON em pedaços arbitrários, como chega pela rede. */
function stream(events: unknown[], chunk = 37) {
  const text = events.map((e) => JSON.stringify(e)).join('\n') + '\n';
  const bytes = new TextEncoder().encode(text);
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (let i = 0; i < bytes.length; i += chunk) controller.enqueue(bytes.slice(i, i + chunk));
      controller.close();
    },
  });
}
const ndjson = (events: unknown[]) => vi.fn(async () => new Response(stream(events), { status: 200 }));
const reply = (status: number, body: unknown) => vi.fn(async () => new Response(JSON.stringify(body), { status }));

const request: NegotiationRequest = {
  moeda: 'EUR', unidades: 100, teto_comprador_centavos: 60000, piso_vendedor_centavos: 56000,
  estilo_comprador: 'equilibrado', estilo_vendedor: 'firme',
};

vi.mock('../src/components/session', () => ({
  useSession: () => ({ connected: true, account: '0x' + '1'.repeat(40) }),
}));

describe('Mesa de negociação', () => {
  it('lê o NDJSON em pedaços e entrega os eventos em ordem', async () => {
    const seen: NegotiationEvent[] = [];
    const fetcher = ndjson([table, ...bids, result]);
    const outcome = await negotiate('https://api.exemplo.app', request, (e) => seen.push(e), fetcher);
    expect(outcome).toEqual({ result });
    expect(seen.map((e) => e.tipo)).toEqual(['mesa', 'lance', 'lance', 'lance', 'resultado']);
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.exemplo.app/agente/negociacao');
    expect(JSON.parse(init.body as string)).toEqual(request);
  });

  it('traduz recusas, conexão perdida, formato estranho e fim sem resultado', async () => {
    const none = () => undefined;
    expect(await negotiate('https://a.app', request, none,
      reply(429, { detail: { codigo: 'LIMITE_DE_USO', mensagem: 'Aguarde um minuto.' } })))
      .toEqual({ failure: { titulo: 'Limite de uso dos agentes atingido', mensagem: 'Aguarde um minuto.' } });
    expect(await negotiate('https://a.app', request, none, reply(503, {})))
      .toMatchObject({ failure: { titulo: 'Rede indisponível' } });
    expect(await negotiate('https://a.app', request, none, vi.fn(async () => { throw new TypeError('rede'); })))
      .toMatchObject({ failure: { titulo: 'Agentes fora do ar' } });
    expect(await negotiate('https://a.app', request, none, ndjson([table, { tipo: 'assinar' }])))
      .toMatchObject({ failure: { titulo: 'Resposta inesperada dos agentes' } });
    expect(await negotiate('https://a.app', request, none, ndjson([table, bids[0]])))
      .toMatchObject({ failure: { titulo: 'Negociação interrompida' } });
  });

  it('converte reais digitados em centavos e formata valores', () => {
    expect(toCents('600,00')).toBe(60000);
    expect(toCents('R$ 1.234,5')).toBe(123450);
    expect(toCents('560.25')).toBe(56025);
    expect(toCents('abc')).toBeUndefined();
    expect(toCents('1,234')).toBeUndefined();
    expect(money('582.77')).toMatch(/582,77/);
  });

  it('mostra os lances, o ajuste do servidor, a faixa e os passos sem botão de assinatura', async () => {
    vi.stubGlobal('fetch', ndjson([table, ...bids, result]));
    const { default: NegotiationPanel } = await import('../src/components/negotiation');
    render(<NegotiationPanel api="https://api.exemplo.app" />);
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar negociação' }));
    await waitFor(() => expect(screen.getByText(/Acordo fechado/)).toBeInTheDocument());
    expect(screen.getByText('Começo em 6,10.')).toBeInTheDocument();
    expect(screen.getByText(/Servidor: lance além do seu limite/)).toBeInTheDocument();
    expect(screen.getByText(/Faixa em que os dois ganham/)).toBeInTheDocument();
    expect(screen.getByText(/582,77/)).toBeInTheDocument();
    expect(screen.getByText(/Pagamento em BRL.*bloqueada/)).toBeInTheDocument();
    expect(screen.getByText('Vendedor: publique a oferta.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /assinar|enviar|aceitar/i })).toBeNull();
    const body = JSON.parse((vi.mocked(fetch).mock.calls[0][1] as RequestInit).body as string);
    // Sem carteira do vendedor, nenhuma carteira vai no pedido.
    expect(body).toEqual({ moeda: 'EUR', unidades: 100, teto_comprador_centavos: 60000, piso_vendedor_centavos: 56000,
      estilo_comprador: 'equilibrado', estilo_vendedor: 'equilibrado' });
    vi.unstubAllGlobals();
  });
});
