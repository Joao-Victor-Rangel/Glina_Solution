'use client';

import { useState } from 'react';
import { zeroAddress, type Address } from 'viem';
import { addresses, currencies, explorerLink, isDemo } from '../config';
import { demoReserveEvents, demoReserves } from '../data/demo';
import { read, type Clients } from '../lib/chain';
import { abis } from '../lib/contracts';
import { explainReason } from '../lib/explanations';
import { dateTime, units } from '../lib/format';
import type { ReserveEvent, ReserveStatus } from '../lib/reserves';
import { RequireConnection } from './shell';
import { useReading, useSession } from './session';
import { ExplanationCard, PageHeader, Panel, Table } from './ui';

type Position = { currency: string; status: ReserveStatus; issuedAt: bigint; reserve: bigint; paused: boolean; oracle?: Address; token?: Address };
const events = {
  AttestationRecorded: 'Comprovação publicada', ReserveDeficit: 'Déficit registrado',
  ReserveRestored: 'Cobertura restabelecida', AttestationRevoked: 'Comprovação revogada',
} as const;
const windowSize = 2_000n;

async function loadPositions(rpc: Clients['rpc']) {
  const block = await rpc.getBlockNumber();
  const rows = await Promise.all(currencies.flatMap((currency) => {
    const address = addresses[currency];
    if (!address) return [];
    return [async function () {
      const token = { address, abi: abis.currency };
      const [status, oracle, paused] = await Promise.all([
        read<ReserveStatus>(rpc, { ...token, functionName: 'reserveStatus' }, block),
        read<Address>(rpc, { ...token, functionName: 'reserveOracle' }, block),
        read<boolean>(rpc, { ...token, functionName: 'paused' }, block),
      ]);
      const record = oracle === zeroAddress ? undefined : await read<{ issuedAt: bigint; reserve: bigint }>(rpc, {
        address: oracle, abi: abis.oracle, functionName: 'reserveOf', args: [address],
      }, block);
      return { currency, status, issuedAt: record?.issuedAt ?? 0n, reserve: record?.reserve ?? 0n,
        paused, oracle: oracle === zeroAddress ? undefined : oracle, token: address };
    }()];
  }));
  return { block, rows };
}

async function loadEvents(rpc: Clients['rpc'], rows: Position[], from: bigint, to: bigint) {
  const sources = [...new Set(rows.flatMap((row) => row.oracle ? [row.oracle] : []).concat(
    addresses.ReserveOracle ? [addresses.ReserveOracle] : [],
  ).map((address) => address.toLowerCase() as Address))];
  if (!sources.length) return [];
  const logs = await Promise.all(Object.keys(events).map((eventName) => rpc.getContractEvents({
    address: sources, abi: abis.oracle, eventName, fromBlock: from, toBlock: to, strict: true,
  })));
  const result = logs.flat().flatMap((log): ReserveEvent[] => {
    const args = log.args as { token: Address; sequence: bigint; issuedAt?: bigint; validUntil?: bigint; reserve?: bigint };
    const row = rows.find((item) => item.token?.toLowerCase() === args.token.toLowerCase());
    if (!row) return [];
    return [{ currency: row.currency, name: log.eventName, sequence: args.sequence, block: log.blockNumber,
      index: log.logIndex, issuedAt: args.issuedAt, validUntil: args.validUntil, reserve: args.reserve, hash: log.transactionHash }];
  });
  return result.sort((left, right) => left.block === right.block ? right.index - left.index : left.block > right.block ? -1 : 1);
}

export default function Reserves() {
  const session = useSession();
  const rpc = session.clients?.rpc;
  const [page, setPage] = useState(0n);
  const view = useReading(rpc ? () => loadPositions(rpc) : undefined, String(session.revision));
  const rows = isDemo ? demoReserves : view.data?.rows;
  const block = view.data?.block;
  const to = block !== undefined && block >= page * windowSize ? block - page * windowSize : 0n;
  const from = to >= windowSize ? to - windowSize + 1n : 0n;
  const history = useReading(rpc && view.data?.rows.length ? () => loadEvents(rpc, view.data!.rows, from, to) : undefined,
    `${session.revision}:${from}:${to}`);
  const logs = isDemo ? demoReserveEvents : history.data;

  return <>
    <PageHeader section="Reservas simuladas" title="Lastro">Consulte a comprovação de reserva de cada moeda e saiba se há espaço para nova emissão.</PageHeader>
    {!isDemo && !rpc && <RequireConnection />}
    {rpc && <div className="actions page-actions"><button className="secondary" onClick={() => { setPage(0n); session.refresh(); }}>Atualizar lastro</button></div>}
    {view.error && <ExplanationCard entry={view.error} />}
    {rpc && !rows && !view.error && <p role="status">Consultando reservas…</p>}
    {rows && rows.length === 0 && <p className="notice">Configure os endereços das moedas para consultar o lastro.</p>}
    {rows && <div className="card-grid reserves-grid">{rows.map(({ currency, issuedAt, status, reserve, paused }) => {
      const reason = paused ? 'PAUSED' : !status.configured ? 'RESERVE_NOT_CONFIGURED' : !status.valid ? 'RESERVE_STALE' :
        !status.covered || status.maxIssuable === 0n ? 'INSUFFICIENT_COVERAGE' : undefined;
      return <Panel key={currency} title={currency}>
        <p className={`status-pill ${reason ? 'warning' : 'positive'}`}>Emissão {reason ? 'bloqueada' : 'liberada pela regra de lastro'}</p>
        <dl className="facts">
          <div><dt>Reserva declarada</dt><dd>{status.sequence ? units(reserve) : '—'}</dd></div>
          <div><dt>Reserva efetiva / total emitido</dt><dd>{status.configured ? units(status.effectiveReserve) : '—'} / {units(status.supply)}</dd></div>
          <div><dt>Cobertura / mínimo exigido</dt><dd>{status.configured && status.supply ? `${units(status.effectiveReserve * 10_000n / status.supply)}%` : '—'} / {units(status.minCoverageBps)}%</dd></div>
          <div><dt>Comprovação</dt><dd>{dateTime(issuedAt)}</dd></div>
          <div><dt>Válida até</dt><dd>{dateTime(status.validUntil)}</dd></div>
          <div><dt>Espaço pelo lastro</dt><dd>{units(status.maxIssuable)} {currency}</dd></div>
        </dl>
        {reason && <ExplanationCard entry={explainReason(reason)} />}
      </Panel>;
    })}</div>}
    <Panel title="Histórico de comprovações">
      <p>O registro indica quem atestou uma reserva simulada. A cobertura depende da validade da comprovação e do total emitido.</p>
      {!isDemo && block !== undefined && <>
        <p>Blocos consultados: {from.toString()} a {to.toString()}.</p>
        <div className="actions"><button className="secondary" disabled={page === 0n} onClick={() => setPage(page - 1n)}>Mais recentes</button>
          <button className="secondary" disabled={from === 0n} onClick={() => setPage(page + 1n)}>Mais antigos</button></div>
      </>}
      {history.error && <ExplanationCard entry={history.error} />}
      {rpc && !!rows?.length && !logs && !history.error && <p role="status">Consultando eventos…</p>}
      {logs && (logs.length ? <Table caption="Eventos de lastro" columns={['Moeda', 'Registro', 'Sequência', 'Comprovação', 'Válida até', 'Reserva', 'Transação']}>
        {logs.map((log) => {
          const link = log.hash && explorerLink('tx', log.hash);
          return <tr key={`${log.hash ?? log.block}-${log.index}`}><th scope="row">{log.currency}</th><td>{events[log.name as keyof typeof events]}</td>
            <td>{log.sequence.toString()}</td><td>{dateTime(log.issuedAt ?? 0n)}</td><td>{dateTime(log.validUntil ?? 0n)}</td>
            <td>{log.reserve === undefined ? '—' : units(log.reserve)}</td><td>{link ? <a href={link}>Ver transação</a> : log.hash ? <code className="hash">{log.hash}</code> : '—'}</td></tr>;
        })}
      </Table> : <p>Sem eventos neste intervalo.</p>)}
    </Panel>
  </>;
}
