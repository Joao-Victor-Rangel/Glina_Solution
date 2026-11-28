import { act, fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { demoAccount, demoUnapproved } from '../src/data/demo';
import { TransferForm } from '../src/components/transfer';
import { reasons } from '../src/lib/explanations';
import type { TransferCheck } from '../src/lib/transfer';

function form(check: TransferCheck) {
  const send = vi.fn(async () => {});
  render(<TransferForm account={demoAccount} available={['COTAS']} check={check} send={send} />);
  fireEvent.change(screen.getByLabelText('Endereço de destino'), { target: { value: demoUnapproved } });
  fireEvent.change(screen.getByLabelText('Quantidade'), { target: { value: '4' } });
  fireEvent.click(screen.getByRole('button', { name: 'Verificar antes de enviar' }));
  return { send, sign: screen.getByRole('button', { name: 'Assinar transferência' }) };
}

describe('Pré-validação da transferência', () => {
  it.each(reasons)('mostra o catálogo e respeita a decisão $codigo', async ({ indice, codigo, titulo, acao_sugerida }) => {
    const ok = codigo === 'OK';
    const check = vi.fn<TransferCheck>(async () => [ok, indice] as const);
    const { send, sign } = form(check);
    expect(await screen.findByRole('heading', { name: titulo })).toBeInTheDocument();
    expect(screen.getByText(acao_sugerida, { exact: false })).toBeInTheDocument();
    expect(check).toHaveBeenCalledWith(expect.objectContaining({ from: demoAccount, amount: 4n, delegated: false }));
    if (ok) {
      expect(sign).toBeEnabled();
      fireEvent.click(sign);
      expect(send).toHaveBeenCalledOnce();
    } else {
      expect(sign).toBeDisabled();
      fireEvent.click(sign);
      expect(send).not.toHaveBeenCalled();
    }
  });

  it('preserva a privacidade do destinatário na explicação de recusa', async () => {
    form(async () => [false, 'RECIPIENT_NOT_APPROVED']);
    const card = (await screen.findByRole('heading', { name: 'Recebimento indisponível' })).closest('article')!;
    expect(card).not.toHaveTextContent(demoUnapproved);
    expect(card).not.toHaveTextContent(/saldo|validade|expir|grupo|jurisdição/i);
  });

  it('exige nova verificação se a quantidade mudar', async () => {
    const { sign } = form(async () => [true, 0]);
    await screen.findByRole('heading', { name: 'Verificação aprovada' });
    expect(sign).toBeEnabled();
    fireEvent.change(screen.getByLabelText('Quantidade'), { target: { value: '5' } });
    expect(sign).toBeDisabled();
    expect(screen.queryByRole('heading', { name: 'Verificação aprovada' })).not.toBeInTheDocument();
  });

  it('descarta uma verificação aprovada que chega depois da edição', async () => {
    let resolve!: (value: readonly [boolean, number]) => void;
    const response = new Promise<readonly [boolean, number]>((finish) => { resolve = finish; });
    const { sign } = form(() => response);
    fireEvent.change(screen.getByLabelText('Quantidade'), { target: { value: '5' } });
    await act(async () => { resolve([true, 0]); });
    expect(sign).toBeDisabled();
  });
});
