'use client';

import { useState, type FormEvent } from 'react';
import { askAgent, legLabel, money, type AgentAnswer, type AgentFailure } from '../lib/agent';
import { useSession } from './session';
import { Panel } from './ui';

const maxLength = 400;

export default function AgentPanel({ api }: { api: string }) {
  const session = useSession();
  const [goal, setGoal] = useState('Quero comprar euros pagando menos que no canal direto.');
  const [useWallet, setUseWallet] = useState(true);
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<AgentAnswer>();
  const [failure, setFailure] = useState<AgentFailure>();
  const wallet = useWallet && session.connected ? session.account : undefined;

  async function submit(event: FormEvent) {
    event.preventDefault();
    const objetivo = goal.trim();
    if (objetivo.length < 3 || busy) return;
    setBusy(true); setAnswer(undefined); setFailure(undefined);
    const result = await askAgent(api, objetivo, wallet);
    if ('answer' in result) setAnswer(result.answer); else setFailure(result.failure);
    setBusy(false);
  }

  const proposal = answer?.proposta;
  return <Panel title="Assistente de proposta (IA)">
    <p>Descreva o que você quer negociar. O assistente lê as ofertas abertas na Sepolia e sugere uma proposta.
      <strong> Ele só propõe:</strong> nada é assinado nem enviado por ele.</p>
    <form className="form" onSubmit={(event) => void submit(event)}>
      <fieldset disabled={busy}>
        <label>Seu objetivo
          <textarea rows={3} maxLength={maxLength} value={goal} onChange={(event) => setGoal(event.target.value)} />
          <small>{goal.length}/{maxLength} caracteres. Não escreva dados pessoais.</small>
        </label>
        {session.connected && session.account && <label className="checkbox">
          <input type="checkbox" checked={useWallet} onChange={(event) => setUseWallet(event.target.checked)} />
          Checar as regras para a carteira conectada
        </label>}
        <div className="actions"><button type="submit" disabled={goal.trim().length < 3}>
          {busy ? 'Consultando…' : 'Pedir proposta'}</button></div>
      </fieldset>
    </form>
    <div aria-live="polite">
      {busy && <p role="status">Lendo o mercado e montando a proposta…</p>}
      {failure && <article className="explanation warning"><h3>{failure.titulo}</h3><p>{failure.mensagem}</p></article>}
      {answer && <div className="well">
        <p className="muted">{answer.modo === 'ia' ? 'Resposta do assistente de IA' : 'Seleção automática (sem IA)'}
          {' · '}{answer.ofertas_abertas} oferta(s) aberta(s){answer.mercado_pausado ? ' · mercado pausado' : ''}</p>
        <p>{answer.explicacao}</p>
        {answer.divergencias.length > 0 && <article className="explanation warning">
          <h3>O servidor descartou parte da resposta</h3>
          <ul>{answer.divergencias.map((item) => <li key={item}>{item}</li>)}</ul>
        </article>}
        {proposal && <>
          <h3>Proposta para a oferta #{proposal.oferta_id}: {proposal.quantidade} {proposal.moeda}</h3>
          <dl className="facts">
            <div><dt>Preço por unidade</dt><dd>{money(proposal.preco_brl)}</dd></div>
            <div><dt>Valor negociado</dt><dd>{money(proposal.bruto_brl)}</dd></div>
            <div><dt>Tarifa</dt><dd>{money(proposal.tarifa_brl)}</dd></div>
            <div><dt>Total que você paga</dt><dd>{money(proposal.total_comprador_brl)}</dd></div>
            <div><dt>No canal direto (referência fictícia)</dt><dd>{money(proposal.compra_direta_brl)}</dd></div>
            <div><dt>Diferença para você</dt><dd>{money(proposal.economia_comprador_brl)}</dd></div>
            <div><dt>Vendedor ganha vs. resgate</dt><dd>{money(proposal.vendedor_ganha_vs_resgate_brl)}</dd></div>
          </dl>
          {proposal.pernas ? <>
            <h4>Regras checadas para a sua carteira</h4>
            {proposal.pernas.map((leg) => <article key={leg.perna} className={`explanation ${leg.passa ? 'positive' : 'warning'}`}>
              <h3>{legLabel[leg.perna] ?? leg.perna}: {leg.passa ? 'passa' : 'bloqueada'}</h3>
              {!leg.passa && <><p>{leg.titulo}</p><p><strong>O que fazer.</strong> {leg.acao}</p></>}
            </article>)}
          </> : <p className="muted">Conecte a carteira para checar as regras de envio para você.</p>}
          <h4>Próximos passos (você assina cada um)</h4>
          <ol>{proposal.passos.map((step) => <li key={step}>{step}</li>)}</ol>
        </>}
        <ul className="muted">{answer.avisos.map((item) => <li key={item}>{item}</li>)}</ul>
      </div>}
    </div>
  </Panel>;
}
