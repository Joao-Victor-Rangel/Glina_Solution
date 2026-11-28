'use client';

import { useState } from 'react';
import { isAddressEqual } from 'viem';
import { addresses, assetAddress, assets, currencies, decimals, isDemo, type Asset } from '../config';
import { demoAccount, demoApproved, demoAssets, demoDate } from '../data/demo';
import { read } from '../lib/chain';
import { abis, assetAbi } from '../lib/contracts';
import { explainReason, OperationError, unknownExplanation } from '../lib/explanations';
import { dateTime, units } from '../lib/format';
import { checkTransfer, transferCall, type Transfer, type TransferCheck } from '../lib/transfer';
import { RequireConnection } from './shell';
import { useReading, useSession, useTransaction } from './session';
import { TransferForm } from './transfer';
import { ExplanationCard, PageHeader, Panel, Table, TransactionFeedback } from './ui';

type Balance = { balance: bigint; locked: bigint; until: bigint };
type Portfolio = { positions: Partial<Record<Asset, Balance>>; credential?: readonly [boolean, number, bigint] };

export default function Wallet() {
  const session = useSession();
  const tx = useTransaction();
  const [demoPositions, setDemoPositions] = useState<Partial<Record<Asset, Balance>>>(demoAssets);
  const [demoReceipt, setDemoReceipt] = useState<string>();
  const available = assets.filter((asset) => isDemo || assetAddress(asset));
  const rpc = session.clients?.rpc;
  const account = isDemo ? demoAccount : session.connected ? session.account : undefined;
  const registry = addresses.IdentityRegistry;
  const result = useReading<Portfolio>(rpc && account ? async () => {
    const block = await rpc.getBlockNumber();
    const [rows, credential] = await Promise.all([
      Promise.all(available.map(async (asset) => {
        const token = { address: assetAddress(asset)!, abi: assetAbi(asset), args: [account] };
        const [balance, locked, [, until]] = await Promise.all([
          read<bigint>(rpc, { ...token, functionName: 'balanceOf' }, block),
          read<bigint>(rpc, { ...token, functionName: 'lockedBalanceOf' }, block),
          read<readonly [bigint, bigint]>(rpc, { ...token, functionName: 'lockOf' }, block),
        ]);
        return [asset, { balance, locked, until }] as const;
      })),
      registry ? read<Portfolio['credential']>(rpc, {
        address: registry, abi: abis.identity, functionName: 'credentialOf', args: [account],
      }, block) : undefined,
    ]);
    return { positions: Object.fromEntries(rows), credential };
  } : undefined, String(session.revision));
  const portfolio = isDemo ? { positions: demoPositions, credential: [true, 1, demoDate + 2_592_000n] as const } : result.data;

  const check: TransferCheck = async (transfer) => {
    if (rpc && !isDemo) return checkTransfer(rpc, transfer);
    const balance = demoPositions[transfer.asset]!;
    if (!isAddressEqual(transfer.from, demoAccount)) return [false, 'SENDER_NOT_APPROVED'];
    if (![demoApproved, demoAccount].some((address) => isAddressEqual(transfer.to, address))) {
      return [false, 'RECIPIENT_NOT_APPROVED'];
    }
    if (transfer.amount > balance.balance) return [false, 'INSUFFICIENT_BALANCE'];
    if (transfer.amount > balance.balance - balance.locked) return [false, 'LOCKUP_ACTIVE'];
    return [true, 'OK'];
  };

  async function send(transfer: Transfer) {
    if (isDemo) {
      setDemoPositions((positions) => {
        const current = positions[transfer.asset]!;
        return { ...positions, [transfer.asset]: {
          ...current, balance: current.balance - (isAddressEqual(transfer.to, demoAccount) ? 0n : transfer.amount),
        } };
      });
      setDemoReceipt(`Transferência simulada de ${units(transfer.amount, decimals(transfer.asset))} ${transfer.asset.toLowerCase()} concluída.`);
      return;
    }
    await tx.send(transferCall(transfer), async () => {
      const [ok, code] = await check(transfer);
      const entry = explainReason(code);
      if (!ok || entry.codigo !== 'OK') throw new OperationError(entry.codigo === 'OK' ? unknownExplanation : entry);
    });
  }

  return <>
    <PageHeader section="Seus ativos" title="Carteira">Veja o que você tem disponível e verifique as regras antes de transferir.</PageHeader>
    {!account && <RequireConnection account />}
    {account && <>
      {!isDemo && <div className="actions page-actions"><button className="secondary" onClick={session.refresh}>Atualizar carteira</button></div>}
      {result.error && <ExplanationCard entry={result.error} />}
      {!portfolio && !result.error && <p role="status">Consultando saldos e credencial…</p>}
      {portfolio && <>
        <div className="card-grid">
          <Panel title="Cotas de investimento"><Balances names={['COTAS']} positions={portfolio.positions} /></Panel>
          <Panel title="Moedas de teste"><Balances names={currencies} positions={portfolio.positions} /></Panel>
        </div>
        <Panel title="Sua credencial">{portfolio.credential ? <dl className="facts">
          <div><dt>Recebe e envia conforme as regras do ativo</dt><dd>{portfolio.credential[0] ? 'Habilitada' : 'Indisponível'}</dd></div>
          <div><dt>Validade registrada</dt><dd>{dateTime(portfolio.credential[2])}</dd></div>
        </dl> : <p>Registro de credenciais sem endereço configurado.</p>}</Panel>
      </>}
      <Panel title="Transferir">
        <p>Confira o motivo e a orientação antes de confirmar.</p>
        {available.length ? <TransferForm account={account} available={available} check={check} send={send} busy={tx.busy}
          demo={isDemo} key={session.revision} /> : <p>Configure o endereço de um ativo para transferir.</p>}
        {demoReceipt && <p role="status" className="positive notice">{demoReceipt}</p>}
        <TransactionFeedback transaction={tx} />
      </Panel>
    </>}
  </>;
}

function Balances({ names, positions }: { names: readonly Asset[]; positions: Portfolio['positions'] }) {
  return <Table caption={names.length === 1 ? 'Saldos de cotas' : 'Saldos em moedas'} columns={['Ativo', 'Saldo', 'Travado', 'Liberação']}>
    {names.map((asset) => {
      const row = positions[asset];
      return <tr key={asset}><th scope="row">{asset === 'COTAS' ? 'Cotas' : asset}</th>
        {row ? <><td>{units(row.balance, decimals(asset))}</td><td>{units(row.locked, decimals(asset))}</td>
          <td>{row.locked ? dateTime(row.until) : '—'}</td></> : <td colSpan={3}>Sem endereço configurado</td>}
      </tr>;
    })}
  </Table>;
}
