'use client';

import { useRef, useState, type FormEvent } from 'react';
import type { Address } from 'viem';
import { decimals, type Asset } from '../config';
import { demoApproved, demoUnapproved } from '../data/demo';
import { explainFailure, explainReason, unknownExplanation, type Explanation } from '../lib/explanations';
import { transferInput, type Transfer, type TransferCheck } from '../lib/transfer';
import { ExplanationCard } from './ui';

export function TransferForm({ available, account, check, send, busy, demo }: {
  available: readonly Asset[]; account: Address; check: TransferCheck;
  send: (transfer: Transfer) => Promise<void>; busy?: boolean; demo?: boolean;
}) {
  const [asset, setAsset] = useState<Asset>(available[0] ?? 'COTAS');
  const [destination, setDestination] = useState('');
  const [source, setSource] = useState('');
  const [amount, setAmount] = useState('');
  const [delegated, setDelegated] = useState(false);
  const [checking, setChecking] = useState(false);
  const [checked, setChecked] = useState<{ explanation: Explanation; approved?: Transfer }>();
  const [localError, setLocalError] = useState('');
  const version = useRef(0);
  const input = transferInput(asset, account, source, destination, amount, delegated);

  function invalidate() {
    version.current++;
    setChecking(false);
    setChecked(undefined);
    setLocalError('');
  }

  async function prevalidate(event: FormEvent) {
    event.preventDefault();
    invalidate();
    if (!input) {
      setLocalError(`Confira o endereço e informe uma quantidade positiva ${decimals(asset) ? 'com até duas casas decimais' : 'inteira'}.`);
      return;
    }
    const current = version.current;
    setChecking(true);
    try {
      const [ok, reason] = await check(input);
      const explanation = explainReason(reason);
      const approved = ok && explanation.codigo === 'OK';
      if (current === version.current) setChecked({
        explanation: !ok && explanation.codigo === 'OK' ? unknownExplanation : explanation,
        approved: approved ? input : undefined,
      });
    } catch (error) {
      if (current === version.current) setChecked({ explanation: explainFailure(error) });
    } finally {
      if (current === version.current) setChecking(false);
    }
  }

  async function submit() {
    if (!checked?.approved) return;
    const transfer = checked.approved;
    invalidate();
    await send(transfer);
  }

  return <form className="form" onSubmit={(event) => void prevalidate(event)}>
    <fieldset disabled={busy}>
      <div className="form-grid">
        <label>Ativo<select value={asset} onChange={(event) => { invalidate(); setAsset(event.target.value as Asset); }}>
          {available.map((name) => <option key={name} value={name}>{name === 'COTAS' ? 'Cotas de investimento' : name}</option>)}
        </select></label>
        <label>Quantidade<input value={amount} inputMode={decimals(asset) ? 'decimal' : 'numeric'} required
          onChange={(event) => { invalidate(); setAmount(event.target.value); }} /></label>
      </div>
      <label>Endereço de destino<input value={destination} required autoComplete="off" spellCheck={false}
        onChange={(event) => { invalidate(); setDestination(event.target.value); }} /></label>
      {demo && <div className="actions">
        <button type="button" className="secondary" onClick={() => {
          invalidate(); setDestination(demoApproved); if (!amount) setAmount('1');
        }}>Usar destino habilitado de teste</button>
        <button type="button" className="secondary" onClick={() => {
          invalidate(); setDestination(demoUnapproved); if (!amount) setAmount('1');
        }}>Testar destino indisponível</button>
      </div>}
      <details><summary>Transferir com permissão de outra carteira</summary>
        <label className="checkbox"><input type="checkbox" checked={delegated} onChange={(event) => {
          invalidate(); setDelegated(event.target.checked);
        }} /> Usar uma permissão concedida à minha carteira</label>
        {delegated && <label>Endereço de origem<input value={source} required autoComplete="off" spellCheck={false}
          onChange={(event) => { invalidate(); setSource(event.target.value); }} /></label>}
      </details>
      <div className="actions">
        <button type="submit" disabled={checking || !available.length}>{checking ? 'Verificando…' : 'Verificar antes de enviar'}</button>
        <button type="button" className="secondary" disabled={!checked?.approved || checking}
          onClick={() => void submit()}>{demo ? 'Simular transferência' : 'Assinar transferência'}</button>
      </div>
    </fieldset>
    <div aria-live="polite">
      {localError && <p className="notice">{localError}</p>}
      {checked && <ExplanationCard entry={checked.explanation} technical />}
    </div>
  </form>;
}
