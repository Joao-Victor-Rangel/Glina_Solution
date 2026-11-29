import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Office from '../src/components/office';
import type { NegotiationEvent } from '../src/lib/negotiation';

vi.mock('../src/config', () => ({ apiUrl: 'https://api.exemplo.test' }));

const negotiate = vi.fn();
vi.mock('../src/lib/negotiation', async (original) => ({
  ...await original<typeof import('../src/lib/negotiation')>(),
  negotiate: (...args: unknown[]) => negotiate(...args),
}));

const table = { tipo: 'mesa', fee_bps: 100 } as unknown as NegotiationEvent;

describe('Escritório: regra contra IA', () => {
  it('compara as mesas com os agentes da API e mostra quando a API recusa', async () => {
    negotiate
      .mockImplementationOnce(async (_url: string, _req: unknown, onEvent: (e: NegotiationEvent) => void) => {
        onEvent(table);
        return { result: { modo: 'ia', lances: 4, acordo: true, preco_centavos: 582 } };
      })
      .mockImplementationOnce(async () => ({ failure: { titulo: 'Muitos pedidos seguidos' } }));
    render(<Office scenario={{ seed: 4012, bps: 100 }} twinTrades={12} twinVolume={3400} pace={0} />);
    fireEvent.click(screen.getByRole('button', { name: 'Montar equipe e negociar' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Renegociar USD' }));
    await screen.findByRole('button', { name: 'Revisar plano' });
    fireEvent.click(screen.getByRole('button', { name: 'Comparar regra e IA' }));
    const rows = within(await screen.findByRole('table', { name: 'Regra e IA nas mesmas mesas' }));
    await screen.findByText(/Sem resposta: Muitos pedidos seguidos/);
    expect(negotiate).toHaveBeenCalledTimes(2);
    expect(negotiate.mock.calls[1][1]).toMatchObject({ moeda: 'USD', teto_comprador_centavos: 23915, piso_vendedor_centavos: 23000 });
    expect(rows.getByText('no Nash')).toBeVisible();
    expect(screen.getByText(/Distância média do Nash: regra R\$ 0,0\d por unidade, IA R\$ 0,00\./)).toBeVisible();
  });
});
