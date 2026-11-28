import { getAddress, isAddress, maxUint256, zeroAddress, type Address } from 'viem';
import { assetAddress, decimals, type Asset } from '../config';
import { read, type Call, type Clients } from './chain';
import { assetAbi } from './contracts';
import { readUnits } from './format';

export type Transfer = { asset: Asset; account: Address; from: Address; to: Address; amount: bigint; delegated: boolean };
export type TransferCheck = (transfer: Transfer) => Promise<readonly [boolean, number | string]>;

export function transferInput(
  asset: Asset, account: Address, from: string, to: string, amount: string, delegated: boolean,
): Transfer | undefined {
  const destination = to.trim();
  const source = delegated ? from.trim() : account;
  const quantity = readUnits(amount, decimals(asset), maxUint256);
  if (!isAddress(destination) || !isAddress(source) || destination.toLowerCase() === zeroAddress ||
      source.toLowerCase() === zeroAddress || quantity === undefined || quantity === 0n) return undefined;
  return { asset, account, from: getAddress(source), to: getAddress(destination), amount: quantity, delegated };
}

function token(transfer: Transfer) {
  const address = assetAddress(transfer.asset);
  if (!address) throw new Error('Ativo sem endereço configurado.');
  return { address, abi: assetAbi(transfer.asset) };
}

export function checkTransfer(rpc: Clients['rpc'], transfer: Transfer) {
  const { account, from, to, amount, delegated } = transfer;
  return read<readonly [boolean, number]>(rpc, {
    ...token(transfer), functionName: delegated ? 'canTransferFrom' : 'canTransfer',
    args: delegated ? [account, from, to, amount] : [from, to, amount],
  });
}

export function transferCall(transfer: Transfer): Call {
  const { from, to, amount, delegated } = transfer;
  return {
    ...token(transfer), functionName: delegated ? 'transferFrom' : 'transfer',
    args: delegated ? [from, to, amount] : [to, amount],
  };
}
