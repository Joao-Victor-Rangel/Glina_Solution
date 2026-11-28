import { afterEach, describe, expect, it, vi } from 'vitest';
import { decodeFunctionData, encodeErrorResult, encodeFunctionResult, getAddress, type EIP1193Provider, type Hex } from 'viem';

const account = '0x000000000000000000000000000000000000d001';
const recipient = '0x000000000000000000000000000000000000d002';
const owner = '0x000000000000000000000000000000000000d003';
const token = '0x000000000000000000000000000000000000d004';
const hash = `0x${'5'.repeat(64)}` as const;

vi.mock('../src/data/deployment-t1.json', () => ({ default: { chainId: 11155111, addresses: { share: token } } }));

afterEach(() => vi.unstubAllEnvs());

describe('Chamadas de carteira sem acesso à rede', () => {
  it('envia canTransfer e canTransferFrom para o contrato usando a ABI gerada', async () => {
    vi.stubEnv('NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS', token);
    vi.resetModules();
    const { clients } = await import('../src/lib/chain');
    const { abis } = await import('../src/lib/contracts');
    const { checkTransfer } = await import('../src/lib/transfer');
    const request = vi.fn(async ({ method, params }: { method: string; params: readonly [{ to: string; data: Hex }] }) => {
      expect(method).toBe('eth_call');
      expect(params[0].to.toLowerCase()).toBe(token);
      const { functionName, args } = decodeFunctionData({ abi: abis.share, data: params[0].data });
      const expected = functionName === 'canTransferFrom' ? [account, owner, recipient] : [account, recipient];
      expect(args).toEqual([...expected.map((address) => getAddress(address)), 5n]);
      return encodeFunctionResult({ abi: abis.share, functionName,
        result: functionName === 'canTransferFrom' ? [false, 12] : [true, 0] });
    });
    const { rpc } = clients({ request } as unknown as EIP1193Provider);
    const base = { asset: 'COTAS', account, to: recipient, amount: 5n } as const;
    await expect(checkTransfer(rpc, { ...base, from: account, delegated: false })).resolves.toEqual([true, 0]);
    await expect(checkTransfer(rpc, { ...base, from: owner, delegated: true })).resolves.toEqual([false, 12]);
    expect(request).toHaveBeenCalledTimes(2);
  });

  it('preserva o hash minerado e explica uma reversão diagnosticada pelo provedor', async () => {
    const { chain } = await import('../src/config');
    const { transact } = await import('../src/lib/chain');
    const { abis } = await import('../src/lib/contracts');
    const revert = encodeErrorResult({ abi: abis.share, errorName: 'WalletNotApproved', args: [recipient] });
    const rpc = {
      simulateContract: vi.fn().mockResolvedValue({ request: {} }),
      waitForTransactionReceipt: vi.fn().mockResolvedValue({ status: 'reverted', transactionHash: hash, blockNumber: 12n }),
      getTransaction: vi.fn().mockResolvedValue({ from: account, to: token, input: '0x00', gas: 30000n, value: 0n }),
      call: vi.fn().mockRejectedValue({ cause: { data: revert } }),
    };
    const wallet = {
      getChainId: vi.fn().mockResolvedValue(chain.id), getAddresses: vi.fn().mockResolvedValue([account]),
      writeContract: vi.fn().mockResolvedValue(hash),
    };
    const hashes = vi.fn();
    const result = await transact({ rpc, wallet } as unknown as import('../src/lib/chain').Clients, account,
      { address: token, abi: abis.share, functionName: 'transfer', args: [recipient, 5n] }, hashes);
    expect(hashes).toHaveBeenCalledWith(hash);
    expect(rpc.call).toHaveBeenCalledWith(expect.objectContaining({ blockNumber: 12n }));
    expect(result).toMatchObject({ hash, success: false, failure: { codigo: 'WalletNotApproved' } });
    expect(JSON.stringify(result)).not.toContain(recipient);
  });
});
