'use client';

import Link from 'next/link';
import { useEffect, useReducer, useRef, useState, type FormEvent, type RefObject } from 'react';
import { apiUrl } from '../config';
import { DIRECT, type Currency } from '../lib/desk';
import { explainReason } from '../lib/explanations';
import { negotiate, toCents, type BidEvent, type Style } from '../lib/negotiation';
import {
  available, CURRENCIES, committed, confirm, dealAt, fingerprint, newDesk, nextLimit, parseIntent, release, renegotiationLimit,
  reserve, ruleDeal, sellerFloor, suggestedBudget, terms, type Deal, type Desk, type Intent, type Mode, type Order,
  type Reservation, type Scenario,
} from '../lib/office';
import { tariff, twin } from '../lib/twin-data';
import { ExplanationCard, PageHeader, Table } from './ui';

// ------------------------------------------------------------------ estado

type Phase = 'pedido' | 'mesas' | 'revisao' | 'resultado';
type Decision = { passo: number; texto: string };
type Outcome = 'liquidado' | 'bloqueado';
type State = {
  phase: Phase; intent: Intent; desks: Desk[]; ledger: Reservation[]; versao: number;
  decisions: Decision[]; outcome?: Outcome; approvedAt?: string; revoked: boolean;
};

type Action =
  | { type: 'start'; intent: Intent; feeBps: number }
  | { type: 'bid'; moeda: Currency; bid: BidEvent }
  | { type: 'fee'; moeda: Currency; feeBps: number }
  | { type: 'done'; moeda: Currency; deal?: Deal; origem: Desk['origem']; nota?: string; motivo?: string }
  | { type: 'renegotiate'; moeda: Currency }
  | { type: 'review' }
  | { type: 'back' }
  | { type: 'revoke'; value: boolean }
  | { type: 'approve'; at: string }
  | { type: 'retry' }
  | { type: 'reset' };

const money = (cents: number) => (cents < 0 ? '−' : '') + `R$ ${(Math.abs(cents) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const unit = (cents: number) => money(cents);
const STATUS: Record<Desk['status'], string> = {
  aguardando: 'Aguardando', negociando: 'Negociando', acordo: 'Acordo reservado',
  sem_acordo: 'Sem acordo', fora_do_orcamento: 'Fora do orçamento',
};
const STEPS = ['Pedido', 'Mesas em paralelo', 'Revisão do plano', 'Resultado'];

function note(state: State, texto: string): Decision[] {
  return [...state.decisions, { passo: state.decisions.length + 1, texto }];
}

function update(state: State, moeda: Currency, change: (desk: Desk) => Desk): Desk[] {
  return state.desks.map((desk) => (desk.moeda === moeda ? change(desk) : desk));
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'start': {
      const desks = action.intent.orders.map((order) => ({ ...newDesk(order, action.feeBps), status: 'negociando' as const }));
      return {
        ...state, phase: 'mesas', intent: action.intent, desks, ledger: [], versao: 1, outcome: undefined, approvedAt: undefined,
        revoked: false, decisions: [{ passo: 1, texto: `Plano v1: ${desks.length} mesas em paralelo, teto de ${money(action.intent.teto)} com tarifas.` }],
      };
    }
    case 'bid':
      return { ...state, desks: update(state, action.moeda, (desk) => ({ ...desk, bids: [...desk.bids, action.bid] })) };
    case 'fee':
      return { ...state, desks: update(state, action.moeda, (desk) => ({ ...desk, feeBps: action.feeBps })) };
    case 'done': {
      const desk = state.desks.find((d) => d.moeda === action.moeda);
      if (!desk || desk.status !== 'negociando') return state;
      const extra = { origem: action.origem, nota: action.nota };
      if (!action.deal) {
        return {
          ...state,
          desks: update(state, action.moeda, (d) => ({ ...d, ...extra, status: 'sem_acordo', deal: undefined, motivo: action.motivo })),
          decisions: note(state, `Mesa ${action.moeda} terminou sem acordo dentro do limite de ${money(desk.teto)}.`),
        };
      }
      // Leitura do saldo e gravação da reserva na mesma transição: duas mesas não reservam o mesmo saldo.
      const free = available(state.ledger, state.intent.teto);
      const ledger = reserve(state.ledger, state.intent.teto, action.moeda, desk.tentativa, state.versao, action.deal.total);
      const ok = ledger[ledger.length - 1]?.estado === 'ativa';
      return {
        ...state, ledger,
        desks: update(state, action.moeda, (d) => ({ ...d, ...extra, deal: action.deal, status: ok ? 'acordo' : 'fora_do_orcamento' })),
        decisions: note(state, ok
          ? `Mesa ${action.moeda} fechou em ${unit(action.deal.preco)} por unidade. Reserva de ${money(action.deal.total)} aceita; restam ${money(free - action.deal.total)}.`
          : `Mesa ${action.moeda} fechou em ${money(action.deal.total)}, mas só restavam ${money(free)}. Reserva recusada: excede em ${money(action.deal.total - free)}.`),
      };
    }
    case 'renegotiate': {
      const desk = state.desks.find((d) => d.moeda === action.moeda)!;
      const ledger = release(state.ledger, action.moeda);
      const teto = nextLimit(state.ledger, state.intent.teto, desk);
      const versao = state.versao + 1;
      return {
        ...state, ledger, versao,
        desks: update(state, action.moeda, (d) => ({
          ...d, history: [...d.history, { tentativa: d.tentativa, teto: d.teto, bids: d.bids, deal: d.deal }],
          tentativa: d.tentativa + 1, teto, status: 'negociando', bids: [], deal: undefined, motivo: undefined, nota: undefined,
        })),
        decisions: note(state, `Plano v${versao}: as outras mesas ficam como estão; a mesa ${action.moeda} renegocia com limite de ${money(teto)} (antes ${money(desk.teto)}).`),
      };
    }
    case 'review':
      return { ...state, phase: 'revisao', decisions: note(state, `Plano v${state.versao} enviado para revisão: ${money(committed(state.ledger))} de ${money(state.intent.teto)}.`) };
    case 'back':
      return { ...state, phase: 'mesas' };
    case 'revoke':
      return { ...state, revoked: action.value };
    case 'approve': {
      if (state.revoked) {
        return {
          ...state, phase: 'resultado', outcome: 'bloqueado', approvedAt: action.at, ledger: release(state.ledger),
          decisions: note(state, `Aceite do plano v${state.versao} bloqueado: a credencial do comprador foi revogada depois do acordo. Reservas liberadas, nada foi movimentado.`),
        };
      }
      return {
        ...state, phase: 'resultado', outcome: 'liquidado', approvedAt: action.at, ledger: confirm(state.ledger),
        decisions: note(state, `Plano v${state.versao} aprovado e liquidado na simulação: ${money(committed(state.ledger))}.`),
      };
    }
    case 'retry': {
      // Nova tentativa de aceite com a credencial válida: reserva de novo os mesmos acordos.
      const versao = state.versao + 1;
      let ledger = state.ledger;
      for (const desk of state.desks) {
        if (desk.deal && desk.status === 'acordo') ledger = reserve(ledger, state.intent.teto, desk.moeda, desk.tentativa, versao, desk.deal.total);
      }
      return {
        ...state, phase: 'revisao', revoked: false, outcome: undefined, ledger, versao,
        decisions: note(state, `Plano v${versao}: mesmos preços, credencial válida, reservas refeitas para nova revisão.`),
      };
    }
    case 'reset':
      return { ...initial(state.intent), phase: 'pedido' };
  }
}

const initial = (intent: Intent): State => ({ phase: 'pedido', intent, desks: [], ledger: [], versao: 0, decisions: [], revoked: false });

function intentText(intent: Intent) {
  const list = intent.orders.map((o) => `${o.unidades} ${o.moeda}`);
  const joined = list.length > 1 ? `${list.slice(0, -1).join(', ')} e ${list[list.length - 1]}` : list[0] ?? '';
  return `Quero comprar ${joined}. Meu orçamento é de ${money(intent.teto)} com as tarifas incluídas. Quero revisar o conjunto antes de aprovar.`;
}

const wait = (ms: number, signal: AbortSignal) => new Promise<void>((resolve) => {
  if (!ms || signal.aborted) return resolve();
  const id = setTimeout(resolve, ms);
  signal.addEventListener('abort', () => { clearTimeout(id); resolve(); }, { once: true });
});

// ------------------------------------------------------------------ página

export default function Office({ scenario, twinTrades, twinVolume, pace = 650 }: {
  scenario: Scenario; twinTrades: number; twinVolume: number; pace?: number;
}) {
  const orders: Order[] = [{ moeda: 'EUR', unidades: 100 }, { moeda: 'USD', unidades: 50 }];
  const start: Intent = { orders, teto: suggestedBudget(orders, scenario.bps), estilo: 'equilibrado', mode: 'regra' };
  const [state, dispatch] = useReducer(reducer, start, initial);
  const runs = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const [record, setRecord] = useState<{ json: string; hash: string } | null>(null);

  useEffect(() => () => runs.current?.abort(), []);
  useEffect(() => { if (state.phase !== 'pedido') heading.current?.focus(); }, [state.phase]);

  async function run(desk: Desk, mode: Mode, estilo: Style, signal: AbortSignal) {
    // Pequeno desencontro entre as mesas para a tela mostrar o paralelismo (zero quando pace = 0).
    const step = pace && pace + (desk.moeda === 'USD' ? 140 : desk.moeda === 'GBP' ? 260 : 0);
    const local = () => ruleDeal(terms(desk, desk.feeBps, desk.teto, estilo));
    if (mode === 'ia' && apiUrl) {
      let fee = desk.feeBps;
      const outcome = await negotiate(apiUrl, {
        moeda: desk.moeda, unidades: desk.unidades, teto_comprador_centavos: desk.teto,
        piso_vendedor_centavos: sellerFloor(desk), estilo_comprador: estilo, estilo_vendedor: 'equilibrado',
      }, (event) => {
        if (signal.aborted) return;
        if (event.tipo === 'mesa') { fee = event.fee_bps; dispatch({ type: 'fee', moeda: desk.moeda, feeBps: fee }); }
        if (event.tipo === 'lance') dispatch({ type: 'bid', moeda: desk.moeda, bid: event });
      });
      if (signal.aborted) return;
      if ('result' in outcome) {
        const r = outcome.result;
        const deal = r.acordo && r.preco_centavos ? dealAt({ unidades: desk.unidades, feeBps: fee }, r.preco_centavos) : undefined;
        dispatch({ type: 'done', moeda: desk.moeda, deal, origem: r.modo, motivo: r.motivo });
        return;
      }
      // Sem resposta dos agentes: a mesa segue com a regra determinística, identificada na tela.
      const fallback = local();
      for (const bid of fallback.bids) {
        await wait(step, signal);
        if (signal.aborted) return;
        dispatch({ type: 'bid', moeda: desk.moeda, bid });
      }
      dispatch({ type: 'done', moeda: desk.moeda, deal: fallback.deal, origem: 'regra',
        nota: `${outcome.failure.titulo}. A mesa seguiu a regra determinística.`, motivo: fallback.deal ? undefined : 'Sem preço comum dentro do limite.' });
      return;
    }
    const { bids, deal } = local();
    for (const bid of bids) {
      await wait(step, signal);
      if (signal.aborted) return;
      dispatch({ type: 'bid', moeda: desk.moeda, bid });
    }
    await wait(step / 2, signal);
    if (signal.aborted) return;
    dispatch({ type: 'done', moeda: desk.moeda, deal, origem: 'regra', motivo: deal ? undefined : 'Sem preço comum dentro do limite.' });
  }

  function launch(desks: Desk[], intent: Intent) {
    runs.current?.abort();
    const controller = new AbortController();
    runs.current = controller;
    void Promise.all(desks.map((desk) => run(desk, intent.mode, intent.estilo, controller.signal)));
  }

  function begin(intent: Intent) {
    setRecord(null);
    dispatch({ type: 'start', intent, feeBps: scenario.bps });
    launch(intent.orders.map((order) => newDesk(order, scenario.bps)), intent);
  }

  function renegotiate(moeda: Currency) {
    const desk = state.desks.find((d) => d.moeda === moeda)!;
    const teto = nextLimit(state.ledger, state.intent.teto, desk);
    dispatch({ type: 'renegotiate', moeda });
    const controller = runs.current && !runs.current.signal.aborted ? runs.current : new AbortController();
    runs.current = controller;
    void run({ ...desk, teto, tentativa: desk.tentativa + 1, bids: [] }, state.intent.mode, state.intent.estilo, controller.signal);
  }

  function reset() {
    runs.current?.abort();
    setRecord(null);
    dispatch({ type: 'reset' });
  }

  // Ficha de execução: montada quando há resultado, com impressão digital SHA-256.
  useEffect(() => {
    if (state.phase !== 'resultado') return;
    const ficha = executionRecord(state, scenario);
    let live = true;
    void fingerprint(ficha).then((hash) => { if (live) setRecord({ json: JSON.stringify(ficha, null, 2), hash }); });
    return () => { live = false; };
  }, [state, scenario]);

  const busy = state.desks.some((d) => d.status === 'negociando');
  const step = { pedido: 0, mesas: 1, revisao: 2, resultado: 3 }[state.phase];

  return <>
    <PageHeader section="Mercado" title="Escritório de câmbio">Monte uma equipe de agentes: cada mesa negocia uma moeda,
      todas trabalham ao mesmo tempo e dividem um único orçamento. Você revisa o plano antes de aprovar.</PageHeader>
    <div className="office-context">
      <p><span className="status-pill positive">Simulação sem carteira</span>
        <span className="muted"> Cenário do Digital Twin v2 · rodada {scenario.seed} · tarifa {tariff(scenario.bps)}</span></p>
      <p className="actions"><Link className="text-link" href="/digital-twin#lab-title">Escolher outra rodada no Twin</Link>
        <Link className="text-link" href="/mercado">Voltar ao mercado</Link></p>
    </div>
    <ol className="steps office-steps" aria-label="Etapas do escritório">
      {STEPS.map((label, index) => <li key={label} className={index === step ? 'current' : index < step ? 'done' : undefined}
        aria-current={index === step ? 'step' : undefined}>{label}</li>)}
    </ol>

    {state.phase === 'pedido'
      ? <IntentForm intent={state.intent} scenario={scenario} twinTrades={twinTrades} twinVolume={twinVolume} onStart={begin} />
      : <>
        <div className="office-workspace">
          <section className="panel office-floor" aria-labelledby="office-floor-title">
            <div className="office-floor-head">
              <h2 id="office-floor-title" ref={state.phase === 'mesas' ? heading : undefined} tabIndex={-1}>Mesas da equipe</h2>
              <span className="muted small">{state.intent.mode === 'ia' ? 'Agentes de IA, com a regra como reserva' : 'Regra determinística, reproduzível'}</span>
            </div>
            <div className="office-desks">{state.desks.map((desk) => <DeskCard key={desk.moeda} desk={desk} />)}</div>
          </section>
          <Budget state={state} busy={busy} onRenegotiate={renegotiate} onReview={() => dispatch({ type: 'review' })} onReset={reset} />
        </div>
        {state.phase === 'revisao' && <Review state={state} heading={heading} dispatch={dispatch} />}
        {state.phase === 'resultado' && <Result state={state} heading={heading} record={record} dispatch={dispatch} onReset={reset} />}
        <details className="panel">
          <summary>Decisões do orçamento e reservas ({state.ledger.length})</summary>
          <ol className="office-decisions">{state.decisions.map((d) => <li key={d.passo}>{d.texto}</li>)}</ol>
          {state.ledger.length > 0 && <Table caption="Reservas do orçamento" columns={['Reserva', 'Mesa', 'Versão', 'Valor', 'Situação']}>
            {state.ledger.map((r) => <tr key={r.id}><th scope="row"><code>{r.id}</code></th><td>{r.moeda}</td><td>v{r.versao}</td>
              <td className="numeric">{money(r.valor)}</td><td>{r.estado}</td></tr>)}
          </Table>}
        </details>
      </>}

    <details className="panel">
      <summary>Como o Escritório decide</summary>
      <ul className="link-list">
        <li>Cada mesa negocia sozinha, com o limite que recebeu. O vendedor de cada mesa tem um piso privado que a equipe não conhece.</li>
        <li>O orçamento é código, não IA: ao fechar, a mesa pede uma reserva do total com tarifa. A reserva só entra se couber no saldo; a segunda mesa a fechar já vê o saldo descontado.</li>
        <li>Se uma reserva é recusada, os acordos já reservados ficam como estão e só aquela mesa renegocia, com limite igual ao saldo que sobrou.</li>
        <li>Ninguém assina pela IA. Ao aprovar, o aceite confere de novo a credencial de cada carteira, como o contrato faz na Sepolia.</li>
      </ul>
      <p className="muted small">Recibos reais na Sepolia: <a href="https://sepolia.etherscan.io/tx/0x830ccbef574e7a13410233a2d167685c1cc5b55bee00a054ef992ccfd3c3ad63">aceite atômico de 100 EUR</a> e
        {' '}<a href="https://sepolia.etherscan.io/tx/0x018a0a306f5966b81f1d983b2c906fb7a3a602d4f8252de13faed8cf0fbd8d86">transferência recusada para carteira sem credencial</a>. Neste exercício, os valores são simulados.</p>
    </details>
  </>;
}

// ------------------------------------------------------------------ pedido

function IntentForm({ intent, scenario, twinTrades, twinVolume, onStart }: {
  intent: Intent; scenario: Scenario; twinTrades: number; twinVolume: number; onStart: (intent: Intent) => void;
}) {
  const [text, setText] = useState(() => intentText(intent));
  const [orders, setOrders] = useState<Order[]>(intent.orders);
  const [teto, setTeto] = useState(((intent.teto) / 100).toFixed(2).replace('.', ','));
  const [estilo, setEstilo] = useState<Style>(intent.estilo);
  const [mode, setMode] = useState<Mode>(intent.mode);
  const [hint, setHint] = useState('');
  const suggested = suggestedBudget(orders, scenario.bps, estilo);
  const cents = toCents(teto);
  const distinct = new Set(orders.map((o) => o.moeda)).size === orders.length;
  const valid = orders.length > 0 && distinct && orders.every((o) => Number.isInteger(o.unidades) && o.unidades >= 1 && o.unidades <= 10_000)
    && cents !== undefined && cents >= 1000;

  function read() {
    const parsed = parseIntent(text);
    if (parsed.orders.length) setOrders(parsed.orders);
    if (parsed.teto) setTeto((parsed.teto / 100).toFixed(2).replace('.', ','));
    setHint(parsed.orders.length
      ? `Entendi ${parsed.orders.map((o) => `${o.unidades} ${o.moeda}`).join(' e ')}${parsed.teto ? ` com teto de ${money(parsed.teto)}` : ''}. Confira os campos.`
      : 'Não achei moedas no texto. Use, por exemplo, “100 EUR e 50 USD”.');
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) onStart({ orders, teto: cents!, estilo, mode });
  }

  return <div className="office-setup">
    <form className="panel form office-intent" onSubmit={submit} aria-labelledby="office-intent-title">
      <h2 id="office-intent-title">O que você quer comprar</h2>
      <label>Pedido em texto livre<textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="actions"><button type="button" className="secondary" onClick={read}>Interpretar o texto</button></div>
      <p role="status" className="muted small">{hint}</p>
      <fieldset>
        <legend>Mesas da equipe</legend>
        {orders.map((order, index) => <div className="office-order" key={index}>
          <label>Moeda<select value={order.moeda} onChange={(e) => setOrders(orders.map((o, i) => (i === index ? { ...o, moeda: e.target.value as Currency } : o)))}>
            {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}</select></label>
          <label>Quantidade<input inputMode="numeric" value={order.unidades || ''} onChange={(e) =>
            setOrders(orders.map((o, i) => (i === index ? { ...o, unidades: Number(e.target.value.replace(/\D/g, '')) } : o)))} /></label>
          {orders.length > 1 && <button type="button" className="secondary" onClick={() => setOrders(orders.filter((_, i) => i !== index))}
            aria-label={`Remover mesa ${order.moeda}`}>Remover</button>}
        </div>)}
        {orders.length < CURRENCIES.length && <button type="button" className="secondary" onClick={() =>
          setOrders([...orders, { moeda: CURRENCIES.find((c) => !orders.some((o) => o.moeda === c))!, unidades: 50 }])}>Adicionar mesa</button>}
        {!distinct && <p className="notice warning">Cada mesa precisa de uma moeda diferente.</p>}
      </fieldset>
      <div className="form-grid">
        <label>Teto total com tarifas (R$)<input inputMode="decimal" value={teto} onChange={(e) => setTeto(e.target.value)} /></label>
        <label>Estilo dos agentes compradores<select value={estilo} onChange={(e) => setEstilo(e.target.value as Style)}>
          <option value="firme">Firme</option><option value="equilibrado">Equilibrado</option><option value="flexivel">Flexível</option></select></label>
      </div>
      <p className="muted small">Teto sugerido para ver o orçamento trabalhar: {money(suggested)}.{' '}
        <button type="button" className="link" onClick={() => setTeto((suggested / 100).toFixed(2).replace('.', ','))}>Usar o sugerido</button></p>
      <fieldset className="mode-switch" aria-label="Quem negocia">
        <button type="button" aria-pressed={mode === 'regra'} onClick={() => setMode('regra')}>
          <strong>Regra reproduzível</strong><span>Mesmos lances toda vez, sem rede</span></button>
        <button type="button" aria-pressed={mode === 'ia'} onClick={() => setMode('ia')} disabled={!apiUrl}>
          <strong>Agentes de IA</strong><span>{apiUrl ? 'Lances da API; a regra assume se ela falhar' : 'API não configurada neste ambiente'}</span></button>
      </fieldset>
      <button type="submit" disabled={!valid}>Montar equipe e negociar</button>
    </form>
    <section className="panel office-scenario" aria-labelledby="office-scenario">
      <h2 id="office-scenario">Cenário de origem</h2>
      <dl className="facts">
        <div><dt>Modelo</dt><dd>Digital Twin v2</dd></div>
        <div><dt>Rodada</dt><dd>{scenario.seed}</dd></div>
        <div><dt>Tarifa das mesas</dt><dd>{tariff(scenario.bps)} ({scenario.bps} bps)</dd></div>
        <div><dt>Negociações entre usuários na rodada</dt><dd>{twinTrades}</dd></div>
        <div><dt>Volume negociado na rodada</dt><dd>€ {twinVolume.toLocaleString('pt-BR')}</dd></div>
      </dl>
      <p className="muted small">A tarifa escolhida no Twin vale para as mesas pela regra. Com IA, vale a tarifa do contrato informada pela API.
        Teto do contrato: {tariff(twin.teto_contrato_bps)}. Preços de referência por unidade: {CURRENCIES.map((c) => `${c} ${money(DIRECT[c][1])} a ${money(DIRECT[c][0])}`).join(' · ')}.</p>
    </section>
  </div>;
}

// ------------------------------------------------------------------ mesas

function DeskCard({ desk }: { desk: Desk }) {
  const [redeem, buy] = [DIRECT[desk.moeda][1], DIRECT[desk.moeda][0]];
  const low = redeem - 15;
  const high = buy + 15;
  const x = (price: number) => `${Math.min(100, Math.max(0, ((price - low) / (high - low)) * 100))}%`;
  const last = desk.bids[desk.bids.length - 1];
  const priced = desk.bids.filter((b) => b.acao === 'propor' && b.preco_centavos !== null);
  const tone = desk.status === 'acordo' ? 'positive' : desk.status === 'sem_acordo' || desk.status === 'fora_do_orcamento' ? 'warning' : 'live';
  return <article className={`office-desk desk-${desk.moeda.toLowerCase()} ${desk.status}`} aria-labelledby={`desk-${desk.moeda}`}>
    <header>
      <h3 id={`desk-${desk.moeda}`}>Mesa {desk.moeda}</h3>
      <span className={`status-pill ${tone}`}>{STATUS[desk.status]}</span>
    </header>
    <p className="muted small">{desk.unidades} {desk.moeda} · limite do comprador {money(desk.teto)} com tarifa {tariff(desk.feeBps)}
      {desk.tentativa > 1 && ` · tentativa ${desk.tentativa}`}</p>
    <div className="desk-table" aria-hidden="true">
      <span className="seat seller">Vendedor</span>
      <span className={`bubble ${last ? last.lado : ''}`} key={desk.bids.length}>{last ? last.mensagem : desk.status === 'negociando' ? 'Abrindo a mesa…' : '—'}</span>
      <span className="seat buyer">Comprador</span>
    </div>
    <div className="desk-track" role="img" aria-label={`Lances entre ${money(low)} e ${money(high)} por unidade`}>
      <span className="track-line" />
      {priced.map((b, i) => <span key={i} className={`tick ${b.lado}`} style={{ left: x(b.preco_centavos!) }} />)}
      {desk.deal && <span className="tick deal" style={{ left: x(desk.deal.preco) }} />}
      <span className="track-label left">resgate {money(redeem)}</span>
      <span className="track-label right">compra direta {money(buy)}</span>
    </div>
    {desk.deal && <dl className="office-cost">
      <dt>Preço por unidade</dt><dd>{unit(desk.deal.preco)}</dd>
      <dt>Valor + tarifa</dt><dd>{money(desk.deal.bruto)} + {money(desk.deal.tarifa)}</dd>
      <dt>Total da mesa</dt><dd>{money(desk.deal.total)}</dd>
    </dl>}
    {desk.motivo && desk.status === 'sem_acordo' && <p className="small">{desk.motivo}</p>}
    {desk.nota && <p className="small muted">{desk.nota}</p>}
    <details className="desk-log">
      <summary>Lances ({desk.bids.length}{desk.history.length ? ` · ${desk.history.length} tentativa anterior` : ''})</summary>
      {desk.history.map((h) => <p key={h.tentativa} className="muted small">Tentativa {h.tentativa}: limite {money(h.teto)},
        {h.deal ? ` acordo em ${unit(h.deal.preco)} (${money(h.deal.total)})` : ' sem acordo'} em {h.bids.length} lances.</p>)}
      <ol>{desk.bids.map((b, i) => <li key={i} className={b.lado}><strong>{b.lado === 'vendedor' ? 'Vendedor' : 'Comprador'}</strong>{' '}
        {b.mensagem}{b.origem === 'ia' ? <span className="tag">IA</span> : <span className="tag">regra</span>}
        {b.ajuste && <small> Servidor: {b.ajuste}.</small>}</li>)}</ol>
    </details>
  </article>;
}

function Budget({ state, busy, onRenegotiate, onReview, onReset }: {
  state: State; busy: boolean; onRenegotiate: (moeda: Currency) => void; onReview: () => void; onReset: () => void;
}) {
  const { teto } = state.intent;
  const used = committed(state.ledger);
  const refused = state.desks.filter((d) => d.status === 'fora_do_orcamento');
  const failed = state.desks.filter((d) => d.status === 'sem_acordo');
  const closed = state.desks.filter((d) => d.status === 'acordo');
  const over = refused.reduce((sum, d) => sum + (d.deal?.total ?? 0), 0);
  const scale = Math.max(teto, used + over) * 1.04;
  const width = (value: number) => `${(value / scale) * 100}%`;
  const done = !busy && state.phase === 'mesas';
  const segments = state.ledger.filter((r) => r.estado === 'ativa' || r.estado === 'confirmada');
  let message: string;
  if (busy) message = `As mesas estão negociando. ${money(teto - used)} livres no teto.`;
  else if (refused.length) {
    const d = refused[0];
    const limit = nextLimit(state.ledger, teto, d);
    message = `O plano excede o teto em ${money(used + d.deal!.total - teto)}. A mesa ${d.moeda} pode renegociar até ${money(limit)} com tarifa.`;
  } else if (failed.length) message = `A mesa ${failed.map((d) => d.moeda).join(' e ')} não fechou dentro do limite. Você pode revisar só o que fechou ou ajustar o pedido.`;
  else message = `O plano cabe no teto. Sobram ${money(teto - used)}.`;
  return <section className="panel office-budget" aria-labelledby="office-budget-title">
    <h2 id="office-budget-title">Orçamento da equipe</h2>
    <dl className="budget-figures">
      <div><dt>Teto com tarifas</dt><dd>{money(teto)}</dd></div>
      <div><dt>{state.outcome === 'liquidado' ? 'Confirmado' : 'Reservado'}</dt><dd>{money(used)}</dd></div>
      <div><dt>Disponível</dt><dd className={teto - used - over < 0 ? 'negative' : ''}>{money(teto - used)}</dd></div>
    </dl>
    <div className="budget-bar" role="img" aria-label={`Reservado ${money(used)} de ${money(teto)}${over ? `; ${money(over)} recusados por exceder o teto` : ''}`}>
      {segments.map((r) => <span key={r.id} className={`segment desk-${r.moeda.toLowerCase()}`} style={{ width: width(r.valor) }}>
        <span>{r.moeda}</span></span>)}
      {refused.map((d) => <span key={d.moeda} className="segment refused" style={{ width: width(d.deal!.total) }}><span>{d.moeda}?</span></span>)}
      <span className="ceiling" style={{ left: width(teto) }}><span>teto</span></span>
    </div>
    <p role="status" className={refused.length ? 'notice warning' : done && !failed.length ? 'notice positive' : 'muted'}>{message}</p>
    {state.phase === 'mesas' && done && <div className="actions">
      {refused.map((d) => <button key={d.moeda} type="button" onClick={() => onRenegotiate(d.moeda)}>Renegociar {d.moeda}</button>)}
      {!refused.length && closed.length > 0 && <button type="button" onClick={onReview}>{failed.length ? 'Revisar plano parcial' : 'Revisar plano'}</button>}
      {state.intent.mode === 'ia' && failed.map((d) => <button key={d.moeda} type="button" className="secondary" onClick={() => onRenegotiate(d.moeda)}>Tentar {d.moeda} de novo</button>)}
      <button type="button" className="secondary" onClick={onReset}>Ajustar pedido</button>
    </div>}
  </section>;
}

// ------------------------------------------------------------------ revisão e resultado

function PlanTable({ state, caption, moved }: { state: State; caption: string; moved?: boolean }) {
  return <Table caption={caption} columns={moved === undefined
    ? ['Mesa', 'Quantidade', 'Preço por unidade', 'Valor ao vendedor', 'Tarifa', 'Total']
    : ['Mesa', 'Entrega ao comprador', 'Pagamento ao vendedor', 'Tarifa', 'Situação']}>
    {state.desks.map((d) => {
      const deal = d.status === 'acordo' ? d.deal : undefined;
      if (moved === undefined) {
        return <tr key={d.moeda}><th scope="row">{d.moeda}</th><td>{d.unidades} {d.moeda}</td>
          {deal ? <><td className="numeric">{unit(deal.preco)}</td><td className="numeric">{money(deal.bruto)}</td>
            <td className="numeric">{money(deal.tarifa)}</td><td className="numeric">{money(deal.total)}</td></>
            : <td colSpan={4}>Sem acordo: fica fora deste plano</td>}</tr>;
      }
      const go = moved && deal;
      return <tr key={d.moeda}><th scope="row">{d.moeda}</th>
        <td className="numeric">{go ? d.unidades : 0} {d.moeda}</td><td className="numeric">{money(go ? deal.bruto : 0)}</td>
        <td className="numeric">{money(go ? deal.tarifa : 0)}</td>
        <td>{!deal ? 'Fora do plano' : moved ? 'Confirmada na simulação' : 'Revertida: nada movimentado'}</td></tr>;
    })}
  </Table>;
}

function Review({ state, heading, dispatch }: { state: State; heading: RefObject<HTMLHeadingElement | null>; dispatch: (a: Action) => void }) {
  const used = committed(state.ledger);
  return <section className="panel office-review" aria-labelledby="office-review-title">
    <h2 id="office-review-title" ref={heading} tabIndex={-1}>Revisão do plano v{state.versao}</h2>
    <p>Total de {money(used)} para um teto de {money(state.intent.teto)}. Sobram {money(state.intent.teto - used)}. Os preços abaixo são os acordados nas mesas.</p>
    <PlanTable state={state} caption="Plano consolidado" />
    <label className="checkbox office-revoke"><input type="checkbox" checked={state.revoked}
      onChange={(e) => dispatch({ type: 'revoke', value: e.target.checked })} />
      Simular credencial do comprador revogada entre o acordo e o aceite</label>
    <div className="actions">
      <button type="button" disabled={used > state.intent.teto} onClick={() => dispatch({ type: 'approve', at: new Date().toISOString() })}>Aprovar e simular aceite</button>
      <button type="button" className="secondary" onClick={() => dispatch({ type: 'back' })}>Voltar às mesas</button>
    </div>
  </section>;
}

function Result({ state, heading, record, dispatch, onReset }: {
  state: State; heading: RefObject<HTMLHeadingElement | null>; record: { json: string; hash: string } | null;
  dispatch: (a: Action) => void; onReset: () => void;
}) {
  const blocked = state.outcome === 'bloqueado';
  const download = record ? `data:application/json;charset=utf-8,${encodeURIComponent(record.json)}` : undefined;
  return <section className="panel office-result" aria-labelledby="office-result-title">
    <h2 id="office-result-title" ref={heading} tabIndex={-1}>{blocked ? 'Aceite bloqueado' : 'Plano liquidado na simulação'}</h2>
    <p role="status" className={`notice ${blocked ? 'warning' : 'positive'}`}>{blocked
      ? 'A credencial do comprador foi revogada depois do acordo. O aceite conferiu de novo e recusou: nenhuma moeda, pagamento ou tarifa saiu do lugar, e as reservas voltaram para o orçamento.'
      : `Todas as operações do plano v${state.versao} foram liquidadas na simulação, cada uma com as três pernas de uma vez.`}</p>
    {blocked && <ExplanationCard entry={explainReason('RECIPIENT_NOT_APPROVED')} />}
    <PlanTable state={state} caption="Movimentações por mesa" moved={!blocked} />
    <div className="office-record">
      <h3>Ficha de execução</h3>
      <p className="muted small">Reúne cenário, pedido, configuração das mesas, lances públicos, decisões do orçamento, aprovação e resultado.
        O piso privado de cada vendedor fica de fora.</p>
      {record ? <>
        <p>Impressão digital SHA-256: <code className="hash">{record.hash}</code></p>
        <div className="actions">
          <a className="button secondary" href={download} download={`ficha-escritorio-${record.hash.slice(0, 8)}.json`}>Baixar ficha (JSON)</a>
        </div>
        <details><summary>Ver a ficha</summary><pre>{record.json}</pre></details>
      </> : <p className="muted">Calculando a impressão digital…</p>}
    </div>
    <div className="actions">
      {blocked ? <button type="button" onClick={() => dispatch({ type: 'retry' })}>Revisar de novo com credencial válida</button>
        : <Link className="button secondary" href="/auditoria">Ver evidências na auditoria</Link>}
      <button type="button" className="secondary" onClick={onReset}>Novo pedido</button>
    </div>
  </section>;
}

function executionRecord(state: State, scenario: Scenario) {
  return {
    formato: 'glina-nexus/ficha-escritorio@1',
    ambiente: 'Simulação sem carteira (dados fictícios)',
    cenario: { modelo: 'Digital Twin v2', rodada: scenario.seed, tarifa_bps: scenario.bps, reproduzir: twin.comando },
    pedido: { ordens: state.intent.orders, teto_centavos: state.intent.teto, estilo: state.intent.estilo, negociacao: state.intent.mode },
    mesas: state.desks.map((d) => ({
      moeda: d.moeda, unidades: d.unidades, tarifa_bps: d.feeBps, origem: d.origem ?? null,
      tentativas: [...d.history, { tentativa: d.tentativa, teto: d.teto, bids: d.bids, deal: d.deal }].map((t) => ({
        tentativa: t.tentativa, limite_comprador_centavos: t.teto,
        lances: t.bids.map((b) => ({ lado: b.lado, acao: b.acao, preco_centavos: b.preco_centavos, origem: b.origem })),
        acordo: t.deal ? { preco_centavos: t.deal.preco, total_centavos: t.deal.total } : null,
      })),
    })),
    orcamento: { reservas: state.ledger, decisoes: state.decisions.map((d) => d.texto) },
    aprovacao: { versao_plano: state.versao, aprovado_em: state.approvedAt ?? null },
    resultado: { situacao: state.outcome ?? null, motivo: state.outcome === 'bloqueado' ? 'RECIPIENT_NOT_APPROVED' : null },
  };
}
