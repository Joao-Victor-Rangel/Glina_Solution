import {
  createPublicClient, createWalletClient, custom, encodeFunctionData, getAddress, isAddressEqual,
  type Abi, type Address, type EIP1193Provider, type Hash,
} from 'viem';
import { chain } from '../config';
import { explainFailure, OperationError, unknownExplanation } from './explanations';

declare global {
  interface Window { ethereum?: EIP1193Provider }
}

export type Call = { address: Address; abi: Abi; functionName: string; args?: readonly unknown[] };
export type Receipt = { hash: Hash; success: boolean; failure?: ReturnType<typeof explainFailure> };

export function clients(provider: EIP1193Provider) {
  const transport = custom(provider, { retryCount: 0 });
  const wallet = createWalletClient({ chain, transport });
  const rpc = createPublicClient({ chain, transport });
  return { wallet, rpc };
}

export type Clients = ReturnType<typeof clients>;

export async function read<Result>(rpc: Clients['rpc'], call: Call, blockNumber?: bigint): Promise<Result> {
  // Os resultados correspondem aos campos da ABI gerada para a chamada.
  return rpc.readContract({ ...call, blockNumber }) as Promise<Result>;
}

export async function transact(
  { rpc, wallet }: Clients, account: Address, call: Call, onHash: (hash: Hash) => void,
  verify?: () => Promise<void>,
): Promise<Receipt> {
  async function assertSession() {
    const [network, accounts] = await Promise.all([wallet.getChainId(), wallet.getAddresses()]);
    if (network !== chain.id || !accounts[0] || !isAddressEqual(getAddress(accounts[0]), account)) {
      throw new OperationError({
        ...unknownExplanation, codigo: 'CONEXAO_ALTERADA', titulo: 'A carteira ou a rede mudou',
        explicacao: 'A sessão da carteira mudou durante a preparação da operação.',
        acao_sugerida: 'Confira a conta e a rede na carteira e refaça a verificação.',
      });
    }
  }
  await assertSession();
  await verify?.();
  const { request } = await rpc.simulateContract({ ...call, account });
  await assertSession();
  const hash = await wallet.writeContract(request);
  onHash(hash);
  const mined = await rpc.waitForTransactionReceipt({ hash, timeout: 120_000, onReplaced: ({ transaction }) => {
    onHash(transaction.hash);
  } });
  if (mined.status === 'success') {
    // Uma substituição pode cancelar a transação ou executar outra chamada.
    if (mined.transactionHash !== hash) {
      const replacement = await rpc.getTransaction({ hash: mined.transactionHash });
      if (!replacement.to || !isAddressEqual(replacement.to, call.address) ||
          replacement.input !== encodeFunctionData(call) || replacement.value !== 0n) {
        return { hash: mined.transactionHash, success: false, failure: unknownExplanation };
      }
    }
    return { hash: mined.transactionHash, success: true };
  }
  // O recibo não inclui revert data. Repetir a chamada no bloco minerado é uma tentativa de diagnóstico.
  try {
    const actual = await rpc.getTransaction({ hash: mined.transactionHash });
    await rpc.call({ account: actual.from, to: actual.to ?? undefined, data: actual.input,
      value: actual.value, gas: actual.gas, blockNumber: mined.blockNumber });
  } catch (error) {
    return { hash: mined.transactionHash, success: false, failure: explainFailure(error) };
  }
  return { hash: mined.transactionHash, success: false, failure: unknownExplanation };
}
