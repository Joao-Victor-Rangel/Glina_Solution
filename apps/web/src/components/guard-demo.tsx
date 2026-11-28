'use client';

import { useState, type CSSProperties } from 'react';
import { demoMarketOffers, demoRefs } from '../data/demo';
import { explainReason } from '../lib/explanations';
import { brl } from '../lib/format';
import { ExplanationCard } from './ui';

// Mesma ordem de `CompliantToken._check`: a primeira regra que falha encerra a verificação.
const rules = [
  { name: 'Ativo em operação', detail: 'O gestor não pausou as movimentações.' },
  { name: 'Remetente habilitado', detail: 'Credencial válida e grupo permitido.' },
  { name: 'Destinatário habilitado', detail: 'Quem recebe também precisa de credencial.' },
  { name: 'Saldo livre', detail: 'A quantidade cabe no saldo fora da carência.' },
  { name: 'Limite por titular', detail: 'O destinatário não passa do teto de cotas.' },
] as const;

const scenarios = [
  { label: '30 cotas para uma carteira habilitada', code: 'OK', stop: undefined },
  { label: '30 cotas para uma carteira sem credencial', code: 'RECIPIENT_NOT_APPROVED', stop: 2 },
  { label: '100 cotas com 40 ainda em carência', code: 'LOCKUP_ACTIVE', stop: 3 },
  { label: '80 cotas para quem já tem 450 de 500', code: 'CONCENTRATION_EXCEEDED', stop: 4 },
] as const;

const state = (index: number, stop: number | undefined) =>
  stop === undefined || index < stop ? 'pass' : index === stop ? 'stop' : 'skip';
const stateLabel = { pass: 'Passou', stop: 'Bloqueou', skip: 'Não avaliada' } as const;

/** Faixa corrida de cotações (exemplo). A lista é duplicada só para o loop visual. */
export function QuoteTicker() {
  const items = demoMarketOffers.map((offer) => {
    const ref = demoRefs[offer.currency];
    return { code: offer.currency, ask: brl(offer.ask), gap: brl(ref.buy - offer.ask) };
  });
  const row = (hidden: boolean) => <ul aria-hidden={hidden || undefined}>{items.map((item) =>
    <li key={item.code}><strong>{item.code}</strong> {item.ask}<span>{item.gap} abaixo da compra direta</span></li>)}
    <li><strong>COTAS</strong> transferência só entre carteiras habilitadas</li></ul>;
  return <div className="ticker" role="region" aria-label="Cotações de exemplo entre usuários">
    <div className="ticker-track">{row(false)}{row(true)}{row(true)}</div>
  </div>;
}

/** Preço entre usuários comparado à compra e ao resgate na instituição (dados de exemplo). */
export function QuoteBoard() {
  return <section className="quotes" aria-labelledby="quotes-title">
    <div className="quotes-text">
      <h2 id="quotes-title" className="statement">Mais barato que comprar, melhor que resgatar.
        <span> Quem precisa de euro compra de quem tem sobrando, com preço entre as duas pontas da instituição.</span></h2>
      <p className="muted">Valores de exemplo, em reais por unidade de moeda de teste.</p>
    </div>
    <ul className="quote-list">
      {demoMarketOffers.map((offer) => {
        const ref = demoRefs[offer.currency];
        const span = Number(ref.buy - ref.redeem);
        const at = (value: bigint) => `${(Number(value - ref.redeem) / span) * 100}%`;
        const saving = ref.buy - offer.ask;
        return <li key={offer.currency} className="quote">
          <div className="quote-main">
            <strong className="quote-code">{offer.currency}</strong>
            <span className="quote-price">{brl(offer.ask)}</span>
            <span className="quote-gain">{brl(saving)} abaixo da compra direta</span>
          </div>
          <div className="quote-bar" style={{ '--p2p': at(offer.ask), '--ref': at(ref.reference) } as CSSProperties}
            role="img" aria-label={`Entre usuários ${brl(offer.ask)}; resgate ${brl(ref.redeem)}; compra direta ${brl(ref.buy)}.`}>
            <i className="quote-dot" />
          </div>
          <div className="quote-scale" aria-hidden="true">
            <span>Resgate {brl(ref.redeem)}</span><span>Compra {brl(ref.buy)}</span>
          </div>
        </li>;
      })}
    </ul>
  </section>;
}

/** Janela do produto: a verificação prévia de uma transferência, interativa. */
export function CheckWindow() {
  const [choice, setChoice] = useState(0);
  const scenario = scenarios[choice];
  const blocked = scenario.stop !== undefined;
  const ran = blocked ? scenario.stop! + 1 : rules.length;

  return <section className="app-window" aria-labelledby="check-title">
    <header className="app-bar">
      <span className="brand-mark" aria-hidden="true" />
      <h2 id="check-title">Teste uma transferência</h2>
      <span className="app-bar-note">Demonstração com dados fictícios</span>
    </header>
    <div className="app-body">
      <div className="app-side">
        <p className="muted">Escolha uma operação. O contrato confere as regras nesta ordem e para na primeira que
          falha, a mesma consulta que a carteira faz antes de pedir sua assinatura.</p>
        <fieldset className="scenarios">
          <legend className="sr-only">Escolha uma transferência de exemplo</legend>
          {scenarios.map((item, index) => <label key={item.code} className="scenario">
            <input type="radio" name="cenario" checked={choice === index} onChange={() => setChoice(index)} />
            <span>{item.label}</span>
          </label>)}
        </fieldset>
      </div>
      <div className="app-main">
        <p className={`verdict ${blocked ? 'stop' : 'pass'}`} aria-live="polite">
          <strong>{blocked ? 'Bloqueada' : 'Liberada'}</strong>
          <span>{blocked ? `Parou na regra ${ran} de ${rules.length}` : `Passou nas ${rules.length} regras`}</span>
        </p>
        <ol className="rules" key={choice}>
          {rules.map((rule, index) => {
            const result = state(index, scenario.stop);
            return <li key={rule.name} className={`rule ${result}`} style={{ '--step': index } as CSSProperties}>
              <span className="rule-index" aria-hidden="true">{index + 1}</span>
              <strong>{rule.name}</strong>
              <span className="rule-detail">{rule.detail}</span>
              <span className="rule-state">{stateLabel[result]}</span>
            </li>;
          })}
        </ol>
        <ExplanationCard entry={explainReason(scenario.code)} />
      </div>
    </div>
  </section>;
}
