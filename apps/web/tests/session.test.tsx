import { act, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import type { EIP1193Provider } from 'viem';

const { share } = vi.hoisted(() => ({ share: '0x000000000000000000000000000000000000d004' }));
vi.mock('../src/data/deployment-t1.json', () => ({ default: { chainId: 11155111, addresses: { share } } }));

afterEach(() => {
  delete window.ethereum;
  vi.unstubAllEnvs();
});

it('só libera os clientes da sessão depois que a carteira informa Sepolia', async () => {
  vi.stubEnv('NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS', share);
  vi.resetModules();
  const { SessionProvider, useSession } = await import('../src/components/session');
  let chainId = '0x1';
  let changeChain: (() => void) | undefined;
  const account = '0x000000000000000000000000000000000000d001';
  const request = vi.fn(async ({ method }: { method: string }) => {
    if (method === 'eth_accounts') return [account];
    if (method === 'eth_chainId') return chainId;
    if (method === 'wallet_switchEthereumChain') return null;
    throw new Error(`RPC inesperado: ${method}`);
  });
  window.ethereum = {
    request, on: (event: string, listener: () => void) => {
      if (event === 'chainChanged') changeChain = listener;
    },
  } as unknown as EIP1193Provider;

  let session: ReturnType<typeof useSession>;
  function Status() {
    session = useSession();
    const { network, clients, connected } = session;
    return <output>{network}: {clients && connected ? 'liberado' : 'bloqueado'}</output>;
  }
  render(<SessionProvider><Status /></SessionProvider>);
  expect(await screen.findByText('1: bloqueado')).toBeInTheDocument();
  expect(request.mock.calls.map(([call]) => call.method).sort()).toEqual(['eth_accounts', 'eth_chainId']);
  await act(() => session.switchNetwork());
  expect(screen.getByText('1: bloqueado')).toBeInTheDocument();

  chainId = `0x${(11155111).toString(16)}`;
  await act(async () => { changeChain?.(); });
  await waitFor(() => expect(screen.getByText('11155111: liberado')).toBeInTheDocument());
});
