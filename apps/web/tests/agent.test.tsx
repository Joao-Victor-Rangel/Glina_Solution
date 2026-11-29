import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { askAgent, money, type AgentAnswer } from '../src/lib/agent';

const answer: AgentAnswer = {
  avisos: ['A IA só propõe.'], ofertas_abertas: 1, mercado_pausado: false, modo: 'ia', divergencias: [],
  explicacao: 'Oferta mais barata que o canal direto.',
  proposta: {
    oferta_id: 2, moeda: 'EUR', quantidade: '1.00', preco_brl: '585.00', preco_centavos: 58500,
    bruto_brl: '585.00', tarifa_brl: '5.85', total_comprador_brl: '590.85', compra_direta_brl: '620.00',
    economia_comprador_brl: '29.15', vendedor_recebe_brl: '585.00', vendedor_ganha_vs_resgate_brl: '34.00',
    pernas: [{ perna: 'ATIVO', passa: true, motivo: 0 },
      { perna: 'PAGAMENTO', passa: false, motivo: 12, titulo: 'Falta autorizar o pagamento', acao: 'Aprove o mercado.' }],
    elegivel: false, passos: ['Conecte a carteira na Sepolia e abra a tela Mercado.'],
  },
};

const reply = (status: number, body: unknown) => vi.fn(async () => new Response(JSON.stringify(body), { status }));

vi.mock('../src/components/session', () => ({
  useSession: () => ({ connected: true, account: '0x' + '1'.repeat(40) }),
}));

describe('Assistente de proposta', () => {
  it('envia só objetivo e carteira e aceita a resposta no formato da API', async () => {
    const fetcher = reply(200, answer);
    expect(await askAgent('https://api.exemplo.app', 'comprar euro', '0xabc', fetcher)).toEqual({ answer });
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.exemplo.app/agente/proposta');
    expect(JSON.parse(init.body as string)).toEqual({ objetivo: 'comprar euro', carteira: '0xabc' });
  });

  it('traduz limite, rede fora, resposta malformada e falha de conexão', async () => {
    const limite = await askAgent('https://a.app', 'x y z', undefined,
      reply(429, { detail: { codigo: 'LIMITE_DE_USO', mensagem: 'Aguarde um minuto.' } }));
    expect(limite).toEqual({ failure: { titulo: 'Limite de uso do assistente atingido', mensagem: 'Aguarde um minuto.' } });
    expect(await askAgent('https://a.app', 'x y z', undefined, reply(503, {})))
      .toMatchObject({ failure: { titulo: 'Rede indisponível' } });
    expect(await askAgent('https://a.app', 'x y z', undefined, reply(200, { modo: 'executar' })))
      .toMatchObject({ failure: { titulo: 'Resposta inesperada do assistente' } });
    expect(await askAgent('https://a.app', 'x y z', undefined, vi.fn(async () => { throw new TypeError('rede'); })))
      .toMatchObject({ failure: { titulo: 'Assistente fora do ar' } });
  });

  it('formata valores em reais e mantém texto fora do formato', () => {
    expect(money('590.85')).toMatch(/590,85/);
    expect(money('abc')).toBe('abc');
  });

  it('mostra a proposta, as regras bloqueadas e os passos sem botão de assinatura', async () => {
    vi.stubGlobal('fetch', reply(200, answer));
    const { default: AgentPanel } = await import('../src/components/agent');
    render(<AgentPanel api="https://api.exemplo.app" />);
    fireEvent.click(screen.getByRole('button', { name: 'Pedir proposta' }));
    await waitFor(() => expect(screen.getByText(/Proposta para a oferta #2/)).toBeInTheDocument());
    expect(screen.getByText(/590,85/)).toBeInTheDocument();
    expect(screen.getByText(/Pagamento em BRL.*bloqueada/)).toBeInTheDocument();
    expect(screen.getByText('Aprove o mercado.', { exact: false })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /assinar|enviar|aceitar/i })).toBeNull();
    const body = JSON.parse((vi.mocked(fetch).mock.calls[0][1] as RequestInit).body as string);
    expect(body.carteira).toBe('0x' + '1'.repeat(40));
    vi.unstubAllGlobals();
  });
});
