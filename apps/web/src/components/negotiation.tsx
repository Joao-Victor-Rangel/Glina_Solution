'use client';

import { useState, type FormEvent } from 'react';
import {
  legLabel, money, negotiate, toCents,
  type BidEvent, type Failure, type NegotiationRequest, type ResultEvent, type Side, type Style, type TableEvent,
} from '../lib/negotiation';
import { useSession } from './session';
import { Panel } from './ui';

type Currency = NegotiationRequest['moeda'];
/** Acordo fechado pelos agentes, para a tela Mercado reproduzir na simulação. */
export type Deal = { moeda: Currency; unidades: number; preco_centavos: number };
// Limites de demonstração por 100 unidades, entre o resgate e a compra direta fictícios.
const demo: Record<Currency, [string, string]> = { EUR: ['600,00', '560,00'], USD: ['500,00', '470,00'], GBP: ['715,00', '680,00'] };
const styles: [Style, string][] = [['firme', 'Firme'], ['equilibrado', 'Equilibrado'], ['flexivel', 'Flexível']];
const sideName: Record<Side, string> = { vendedor: 'Agente do vendedor', comprador: 'Agente do comprador' };
const actionName = { propor: 'propõe', aceitar: 'aceita', desistir: 'encerra' } as const;
const modeName = { ia: 'Os dois agentes usaram IA', regra: 'Regra automática de concessão (sem IA)', misto: 'IA com trechos na regra automática' } as const;
const address = /^0x[0-9a-fA-F]{40}$/;

function perUnit(cents: number | null) {
  return cents === null ? '' : `${money((cents / 100).toFixed(2))} por unidade`;
}

function RangeBar({ result }: { result: ResultEvent }) {
  if (!result.faixa) return null;
  const { min_centavos: min, max_centavos: max } = result.faixa;
  const at = (p: number) => `${max === min ? 50 : ((p - min) / (max - min)) * 100}%`;
  return <figure className="range">
    <figcaption>Faixa em que os dois ganham: {perUnit(min)} a {perUnit(max)}</figcaption>
    <div className="range-track" role="img" aria-label={`Faixa de ${perUnit(min)} a ${perUnit(max)}${result.nash ? `, ponto de Nash em ${perUnit(result.nash.preco_centavos)}` : ''}${result.preco_centavos ? `, acordo em ${perUnit(result.preco_centavos)}` : ''}`}>
      {result.nash && <span className="range-mark nash" style={{ left: at(result.nash.preco_centavos) }} />}
      {result.preco_centavos !== undefined && <span className="range-mark deal" style={{ left: at(result.preco_centavos) }} />}
    </div>
    <div className="range-legend">
      <span>mínimo do vendedor</span>
      {result.preco_centavos !== undefined && <span><i className="dot deal" /> acordo</span>}
      <span><i className="dot nash" /> ponto de Nash</span>
      <span>máximo do comprador</span>
    </div>
  </figure>;
}

export default function NegotiationPanel({ api, onDeal }: { api: string; onDeal?: (deal: Deal) => void }) {
  const session = useSession();
  const [currency, setCurrency] = useState<Currency>('EUR');
  const [units, setUnits] = useState('100');
  const [ceiling, setCeiling] = useState(demo.EUR[0]);
  const [floor, setFloor] = useState(demo.EUR[1]);
  const [buyerStyle, setBuyerStyle] = useState<Style>('equilibrado');
  const [sellerStyle, setSellerStyle] = useState<Style>('equilibrado');
  const [buyerWallet, setBuyerWallet] = useState('');
  const [sellerWallet, setSellerWallet] = useState('');
  const [busy, setBusy] = useState(false);
  const [table, setTable] = useState<TableEvent>();
  const [bids, setBids] = useState<BidEvent[]>([]);
  const [result, setResult] = useState<ResultEvent>();
  const [failure, setFailure] = useState<Failure>();

  const unitCount = Number(units);
  const ceilingCents = toCents(ceiling);
  const floorCents = toCents(floor);
  const buyer = buyerWallet.trim() || (session.connected ? session.account ?? '' : '');
  const seller = sellerWallet.trim();
  const invalid = !Number.isInteger(unitCount) || unitCount < 1 || unitCount > 100_000
    || !ceilingCents || ceilingCents < 1_000 || !floorCents || floorCents < 1_000
    || (buyer !== '' && !address.test(buyer)) || (seller !== '' && !address.test(seller))
    || (buyer !== '' && buyer.toLowerCase() === seller.toLowerCase());

  function changeCurrency(next: Currency) {
    setCurrency(next);
    setCeiling(demo[next][0]);
    setFloor(demo[next][1]);
    setUnits('100');
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (invalid || busy || !ceilingCents || !floorCents) return;
    setBusy(true); setTable(undefined); setBids([]); setResult(undefined); setFailure(undefined);
    const request: NegotiationRequest = {
      moeda: currency, unidades: unitCount, teto_comprador_centavos: ceilingCents, piso_vendedor_centavos: floorCents,
      estilo_comprador: buyerStyle, estilo_vendedor: sellerStyle,
      ...(buyer && seller ? { carteira_comprador: buyer, carteira_vendedor: seller } : {}),
    };
    const outcome = await negotiate(api, request, (item) => {
      if (item.tipo === 'mesa') setTable(item);
      else if (item.tipo === 'lance') setBids((current) => [...current, item]);
    });
    if ('result' in outcome) setResult(outcome.result); else setFailure(outcome.failure);
    setBusy(false);
  }

  const next: Side = bids.length % 2 === 0 ? 'vendedor' : 'comprador';
  const deal: Deal | undefined = result?.acordo && result.preco_centavos && table
    ? { moeda: table.moeda as Currency, unidades: table.unidades, preco_centavos: result.preco_centavos } : undefined;
  return <Panel title="Mesa de negociação com agentes de IA">
    <p>Dois agentes de IA negociam em rodadas: um representa o vendedor e o outro o comprador. Cada um conhece
      só o próprio limite. O servidor arbitra cada lance, e no fim mostra a faixa em que os dois ganham e o ponto
      de Nash. <strong>Os agentes só negociam:</strong> nada é assinado nem enviado por eles.</p>
    <form className="form" onSubmit={(event) => void submit(event)}>
      <fieldset disabled={busy}>
        <div className="form-grid">
          <label>Moeda
            <select value={currency} onChange={(event) => changeCurrency(event.target.value as Currency)}>
              <option value="EUR">EUR</option><option value="USD">USD</option><option value="GBP">GBP</option>
            </select>
          </label>
          <label>Quantidade (unidades inteiras)
            <input inputMode="numeric" value={units} onChange={(event) => setUnits(event.target.value)} />
          </label>
          <label>Vendedor recebe no mínimo (R$, líquido)
            <input inputMode="decimal" value={floor} onChange={(event) => setFloor(event.target.value)} />
          </label>
          <label>Comprador paga no máximo (R$, com tarifa)
            <input inputMode="decimal" value={ceiling} onChange={(event) => setCeiling(event.target.value)} />
          </label>
          <label>Estilo do vendedor
            <select value={sellerStyle} onChange={(event) => setSellerStyle(event.target.value as Style)}>
              {styles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>Estilo do comprador
            <select value={buyerStyle} onChange={(event) => setBuyerStyle(event.target.value as Style)}>
              {styles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
        </div>
        <details>
          <summary>Checar as carteiras na Sepolia (opcional)</summary>
          <div className="form-grid">
            <label>Carteira do vendedor
              <input placeholder="0x…" value={sellerWallet} onChange={(event) => setSellerWallet(event.target.value)} />
            </label>
            <label>Carteira do comprador
              <input placeholder={session.connected && session.account ? session.account : '0x…'} value={buyerWallet}
                onChange={(event) => setBuyerWallet(event.target.value)} />
            </label>
          </div>
          <small className="muted">Com as duas carteiras, o servidor confere as três transferências da liquidação no preço
            acordado. A carteira conectada entra como comprador se o campo ficar vazio.</small>
        </details>
        <div className="actions"><button type="submit" disabled={invalid}>{busy ? 'Negociando…' : 'Iniciar negociação'}</button></div>
      </fieldset>
    </form>

    <div aria-live="polite">
      {failure && <article className="explanation warning"><h3>{failure.titulo}</h3><p>{failure.mensagem}</p></article>}
      {table && <p className="muted">{table.unidades} {table.moeda} · tarifa de {table.fee_bps / 100}% paga pelo comprador ·
        até {table.lances_maximos} lances · {table.ia ? 'agentes com IA' : 'IA indisponível: regra automática'}
        {table.mercado_pausado ? ' · mercado pausado' : ''}</p>}
      {(bids.length > 0 || busy) && <ol className="negotiation-log">
        {bids.map((bid, index) => <li key={index} className={`bid ${bid.lado} ${bid.acao}`}>
          <div className="bid-meta">
            <strong>{sideName[bid.lado]}</strong> {actionName[bid.acao]}
            {bid.acao !== 'desistir' && <span className="price-chip">{perUnit(bid.preco_centavos)}</span>}
            <span className="tag">{bid.origem === 'ia' ? 'IA' : 'regra'}</span>
          </div>
          {bid.mensagem && <p>{bid.mensagem}</p>}
          {bid.ajuste && <p className="bid-fix">Servidor: {bid.ajuste}.</p>}
        </li>)}
        {busy && !result && <li className={`bid ${next} thinking`} role="status">{sideName[next]} está pensando…</li>}
      </ol>}

      {result && <div className="well">
        <h3>{result.acordo ? `Acordo fechado: ${perUnit(result.preco_centavos ?? null)}` : 'Sem acordo'}</h3>
        <p className="muted">{modeName[result.modo]} · {result.lances} lance(s) · {result.ajustes_do_servidor} ajuste(s) do servidor
          {result.falhas_ia.length > 0 ? ` · ${result.falhas_ia.join('; ')}` : ''}</p>
        {result.motivo && <p>{result.motivo}</p>}
        <RangeBar result={result} />
        {result.acordo && <dl className="facts">
          <div><dt>Valor negociado</dt><dd>{money(result.bruto_brl ?? '')}</dd></div>
          <div><dt>Tarifa</dt><dd>{money(result.tarifa_brl ?? '')}</dd></div>
          <div><dt>Comprador paga</dt><dd>{money(result.total_comprador_brl ?? '')}</dd></div>
          <div><dt>Vendedor recebe</dt><dd>{money(result.vendedor_recebe_brl ?? '')}</dd></div>
          <div><dt>Comprador abaixo do seu máximo</dt><dd>{money(result.folga_comprador_brl ?? '')}</dd></div>
          <div><dt>Vendedor acima do seu mínimo</dt><dd>{money(result.folga_vendedor_brl ?? '')}</dd></div>
          <div><dt>Economia vs. compra direta (fictícia)</dt><dd>{money(result.economia_vs_direto_brl ?? '')}</dd></div>
          <div><dt>Ganho vs. resgate (fictício)</dt><dd>{money(result.ganho_vs_resgate_brl ?? '')}</dd></div>
          {result.distancia_nash_brl && <div><dt>Distância do ponto de Nash</dt><dd>{money(result.distancia_nash_brl)}</dd></div>}
        </dl>}
        {result.pernas && <>
          <h4>Regras checadas na Sepolia para as carteiras</h4>
          {result.pernas.map((leg) => <article key={leg.perna} className={`explanation ${leg.passa ? 'positive' : 'warning'}`}>
            <h3>{legLabel[leg.perna] ?? leg.perna}: {leg.passa ? 'passa' : 'bloqueada'}</h3>
            {!leg.passa && <><p>{leg.titulo}</p><p><strong>O que fazer.</strong> {leg.acao}</p></>}
          </article>)}
        </>}
        {result.aviso_pernas && <p className="muted">{result.aviso_pernas}</p>}
        {result.passos && <>
          <h4>Próximos passos (cada parte assina na própria carteira)</h4>
          <ol>{result.passos.map((step) => <li key={step}>{step}</li>)}</ol>
        </>}
        {deal && onDeal && <div className="actions">
          <button type="button" className="secondary" onClick={() => onDeal(deal)}>Levar o acordo para a simulação</button>
          <small className="muted">Cria a oferta e a proposta no simulador do navegador, sem carteira, para revisar e simular o aceite.</small>
        </div>}
        {table && <ul className="muted">{table.avisos.map((item) => <li key={item}>{item}</li>)}</ul>}
      </div>}
    </div>
  </Panel>;
}
