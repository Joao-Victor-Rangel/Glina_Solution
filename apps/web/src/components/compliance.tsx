'use client';

import { useState } from 'react';
import { assetAddress, assets, decimals, isDemo, type Asset } from '../config';
import { demoAssets } from '../data/demo';
import { read } from '../lib/chain';
import { assetAbi, type Policy } from '../lib/contracts';
import { explainNamedError } from '../lib/explanations';
import { readUnits, units } from '../lib/format';
import { RequireConnection } from './shell';
import { useReading, useSession, useTransaction } from './session';
import { ExplanationCard, PageHeader, Panel, TransactionFeedback } from './ui';

type State = { policy: Policy; version: number; maxLockup: bigint; paused: boolean; manager: boolean; pauser: boolean };
const day = 86_400n;

function groups(mask: bigint) {
  return Array.from({ length: 256 }, (_, index) => index).filter((index) => mask & (1n << BigInt(index)));
}

function cap(value: bigint, asset: Asset) {
  return value === 0n ? 'Sem teto' : units(value, decimals(asset));
}

function duration(seconds: bigint) {
  if (seconds === 0n) return 'Sem carência';
  return seconds % day === 0n ? `${seconds / day} dias` : `${seconds} segundos`;
}

export default function Compliance() {
  const session = useSession();
  const tx = useTransaction();
  const choices = assets.filter((asset) => isDemo || assetAddress(asset));
  const [asset, setAsset] = useState<Asset>(choices[0] ?? 'COTAS');
  const [demoPolicies, setDemoPolicies] = useState<Partial<Record<Asset, State>>>({});
  const [demoNotice, setDemoNotice] = useState('');
  const rpc = session.clients?.rpc;
  const address = assetAddress(asset);
  const abi = assetAbi(asset);
  const account = session.account;
  const view = useReading<State>(rpc && address ? async () => {
    const block = await rpc.getBlockNumber();
    const call = { address, abi };
    const [policy, version, maxLockup, paused] = await Promise.all([
      read<Policy>(rpc, { ...call, functionName: 'policy' }, block),
      read<number>(rpc, { ...call, functionName: 'policyVersion' }, block),
      read<bigint>(rpc, { ...call, functionName: 'MAX_LOCKUP' }, block),
      read<boolean>(rpc, { ...call, functionName: 'paused' }, block),
    ]);
    if (!account) return { policy, version, maxLockup, paused, manager: false, pauser: false };
    const roles = await Promise.all(['POLICY_ADMIN_ROLE', 'PAUSER_ROLE'].map(async (functionName) => {
      const role = await read<`0x${string}`>(rpc, { ...call, functionName }, block);
      return read<boolean>(rpc, { ...call, functionName: 'hasRole', args: [role, account] }, block);
    }));
    return { policy, version, maxLockup, paused, manager: roles[0], pauser: roles[1] };
  } : undefined, `${asset}:${session.revision}`);
  const current = isDemo ? demoPolicies[asset] ?? {
    ...demoAssets[asset], maxLockup: 730n * day, paused: false, manager: true, pauser: true,
  } : view.data;

  function updateDemo(state: State, message: string) {
    setDemoPolicies((previous) => ({ ...previous, [asset]: state }));
    setDemoNotice(message);
  }

  return <>
    <PageHeader section="Gestão de regras" title="Compliance">Veja os limites de cada ativo e confira o impacto de uma nova política antes de aplicá-la.</PageHeader>
    {!isDemo && !rpc && <RequireConnection />}
    {!choices.length && <p className="notice">Configure pelo menos um ativo para consultar sua política.</p>}
    {choices.length > 0 && <div className="actions page-actions">
      <label>Ativo da política<select value={asset} disabled={tx.busy} onChange={(event) => {
        setAsset(event.target.value as Asset); setDemoNotice('');
      }}>{choices.map((name) => <option key={name}>{name}</option>)}</select></label>
      {!isDemo && rpc && <button className="secondary" onClick={session.refresh} disabled={tx.busy}>Atualizar política</button>}
    </div>}
    {view.error && <ExplanationCard entry={view.error} />}
    {rpc && address && !current && !view.error && <p role="status">Consultando política…</p>}
    {current && <div className="split">
      <div>
        <Panel title="Política atual">
          <dl className="facts">
            <div><dt>Teto por carteira</dt><dd>{cap(current.policy.maxBalance, asset)}</dd></div>
            <div><dt>Grupos permitidos</dt><dd>{groups(current.policy.allowedGroups).join(', ')}</dd></div>
            <div><dt>Carência em nova emissão</dt><dd>{duration(current.policy.lockupSeconds)}</dd></div>
            <div><dt>Versão</dt><dd>{current.version}</dd></div>
            <div><dt>Movimentações</dt><dd>{current.paused ? 'Pausadas' : 'Ativas'}</dd></div>
          </dl>
        </Panel>
        <Panel title="Pausa e retomada">
          <p>{current.pauser ? 'Sua carteira tem permissão para pausar e retomar este ativo.' : 'Apenas carteiras com permissão de pausa podem mudar este estado.'}</p>
          <button className="secondary" disabled={!current.pauser || tx.busy} onClick={() => {
            if (isDemo) updateDemo({ ...current, paused: !current.paused }, current.paused ? 'Retomada simulada.' : 'Pausa simulada.');
            else if (address) void tx.send({ address, abi, functionName: current.paused ? 'unpause' : 'pause' });
          }}>{current.paused ? 'Retomar movimentações' : 'Pausar movimentações'}</button>
        </Panel>
      </div>
      <Panel title="Nova política">
        {!isDemo && !session.connected && <RequireConnection account />}
        {!isDemo && session.connected && !current.manager && <ExplanationCard entry={explainNamedError('AccessControlUnauthorizedAccount')} />}
        <PolicyForm key={`${asset}:${current.version}:${session.revision}`} state={current} asset={asset} busy={tx.busy}
          save={(policy) => {
            if (isDemo) updateDemo({ ...current, policy, version: current.version + 1 }, 'Nova política registrada na simulação.');
            else if (address) void tx.send({ address, abi, functionName: 'setPolicy', args: [policy] });
          }} />
      </Panel>
    </div>}
    {demoNotice && <p className="notice positive" role="status">{demoNotice}</p>}
    <TransactionFeedback transaction={tx} />
  </>;
}

function PolicyForm({ state, asset, busy, save }: { state: State; asset: Asset; busy: boolean; save: (policy: Policy) => void }) {
  const [max, setMax] = useState(units(state.policy.maxBalance, decimals(asset)).replaceAll('.', ''));
  const [allowed, setAllowed] = useState(groups(state.policy.allowedGroups).join(', '));
  const inDays = state.policy.lockupSeconds % day === 0n;
  const [timeUnit, setTimeUnit] = useState(inDays ? 'dias' : 'segundos');
  const [lock, setLock] = useState(String(inDays ? state.policy.lockupSeconds / day : state.policy.lockupSeconds));
  const maxBalance = readUnits(max, decimals(asset));
  const lockInput = readUnits(lock, 0);
  const lockupSeconds = lockInput === undefined ? undefined : lockInput * (timeUnit === 'dias' ? day : 1n);
  const candidates = allowed.split(',').map((item) => item.trim());
  const validGroups = candidates.every((item) => /^\d{1,3}$/.test(item) && Number(item) <= 255);
  const allowedGroups = validGroups ? candidates.reduce((mask, group) => mask | (1n << BigInt(group)), 0n) : 0n;
  const next = maxBalance !== undefined && allowedGroups && lockupSeconds !== undefined && lockupSeconds <= state.maxLockup
    ? { maxBalance, allowedGroups, lockupSeconds } : undefined;
  const removed = next ? groups(state.policy.allowedGroups & ~next.allowedGroups) : [];
  const added = next ? groups(next.allowedGroups & ~state.policy.allowedGroups) : [];
  return <form className="form" onSubmit={(event) => { event.preventDefault(); if (next && state.manager && !busy) save(next); }}>
    <fieldset disabled={busy}>
      <label>Teto por carteira<input value={max} onChange={(event) => setMax(event.target.value)} inputMode="decimal" required />
        <small>Use 0 para deixar o ativo sem teto.</small>
      </label>
      <label>Grupos permitidos<input value={allowed} onChange={(event) => setAllowed(event.target.value)} required />
        <small>Informe um ou mais grupos entre 0 e 255, separados por vírgulas.</small>
      </label>
      <div className="form-grid">
        <label>Prazo de carência<input value={lock} inputMode="numeric" onChange={(event) => setLock(event.target.value)} required /></label>
        <label>Unidade do prazo<select value={timeUnit} onChange={(event) => setTimeUnit(event.target.value)}>
          <option>dias</option><option>segundos</option></select></label>
      </div>
      <small>Carência máxima: {duration(state.maxLockup)}.</small>
      {next ? <div className="notice">
        <h3>Prévia do impacto</h3>
        <p>Versão {(state.version + 1) >>> 0}. Teto por carteira: {cap(next.maxBalance, asset)}. Carência: {duration(next.lockupSeconds)}.</p>
        {(removed.length > 0 || added.length > 0) && <p>Grupos incluídos: {added.join(', ') || '—'}. Grupos removidos: {removed.join(', ') || '—'}.</p>}
        <p>O teto vale para novas entradas e a carência para novas emissões. Propostas abertas que dependem desta política precisarão ser refeitas.</p>
      </div> : <p className="notice" role="status">Confira o teto, informe pelo menos um grupo válido e respeite a carência máxima.</p>}
      <button disabled={!next || !state.manager}>{isDemo ? 'Simular nova política' : 'Assinar nova política'}</button>
    </fieldset>
  </form>;
}
