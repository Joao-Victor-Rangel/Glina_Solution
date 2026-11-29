'use client';

import Link from 'next/link';
import { useEffect, useReducer, useRef, useState, type FormEvent, type RefObject } from 'react';
import { apiUrl, explorerLink } from '../config';
import { marketAddress, originRecord } from '../lib/chain-origin';
import { DIRECT, gains, nash, type Currency, type DeskTerms } from '../lib/desk';
import { explainReason } from '../lib/explanations';
import { negotiate, toCents, type BidEvent, type Style } from '../lib/negotiation';
import {
  AI_LIMITS, available, cartMandate, CURRENCIES, committed, confirm, dealAt, fingerprint, intentMandate, newDesk, nextLimit,
  parseIntent, release, reserve, ruleDeal, sellerFloor, suggestedBudget, teamPolicies, TEMPLATES, terms, type Deal, type Desk,
  type Intent, type Mode, type Order, type Reservation, type Scenario, type Template,
} from '../lib/office';
import { tariff, twin } from '../lib/twin-data';
import { ExplanationCard, PageHeader, Table } from './ui';

// ------------------------------------------------------------------ estado

type Phase = 'pedido' | 'mesas' | 'revisao' | 'resultado';
type Kind = 'plano' | 'mandato' | 'reserva' | 'recusa' | 'sem_acordo' | 'renegociacao' | 'revisao' | 'aprovacao' | 'bloqueio';
type Decision = { passo: number; texto: string; tipo: Kind; ms: number };
type Outcome = 'liquidado' | 'bloqueado';
type Mandates = { intencao?: string; carrinho?: string };
type State = {
  phase: Phase; intent: Intent; desks: Desk[]; ledger: Reservation[]; versao: number;
  decisions: Decision[]; outcome?: Outcome; startedAt?: number; approvedAt?: string; revoked: boolean; mandates: Mandates;
};

type Action =
  | { type: 'start'; intent: Intent; feeBps: number; at: number }
  | { type: 'bid'; moeda: Currency; bid: BidEvent }
  | { type: 'fee'; moeda: Currency; feeBps: number }
  | { type: 'done'; moeda: Currency; deal?: Deal; origem: Desk['origem']; nota?: string; motivo?: string; at: number }
  | { type: 'renegotiate'; moeda: Currency; at: number }
  | { type: 'review'; at: number }
  | { type: 'back' }
  | { type: 'revoke'; value: boolean }
  | { type: 'approve'; at: number }
  | { type: 'retry'; at: number }
  | { type: 'mandate'; kind: keyof Mandates; hash: string; at: number }
  | { type: 'reset' };

const money = (cents: number) => (cents < 0 ? '−' : '') + `R$ ${(Math.abs(cents) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const unit = (cents: number) => money(cents);
const STATUS: Record<Desk['status'], string> = {
  aguardando: 'Aguardando', negociando: 'Negociando', acordo: 'Acordo reservado',
  sem_acordo: 'Sem acordo', fora_do_orcamento: 'Fora do orçamento',
};
const STEPS = ['Pedido', 'Mesas em paralelo', 'Revisão do plano', 'Resultado'];
const KIND: Record<Kind, string> = {
  plano: 'Plano', mandato: 'Mandato', reserva: 'Reserva', recusa: 'Recusa', sem_acordo: 'Sem acordo',
  renegociacao: 'Renegociação', revisao: 'Revisão', aprovacao: 'Aprovação', bloqueio: 'Bloqueio',
};
const short = (hash?: string) => (hash ? `${hash.slice(0, 10)}…${hash.slice(-6)}` : '');

function note(state: State, texto: string, tipo: Kind, at: number): Decision[] {
  return [...state.decisions, { passo: state.decisions.length + 1, texto, tipo, ms: Math.max(0, at - (state.startedAt ?? at)) }];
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
        revoked: false, startedAt: action.at, mandates: {},
        decisions: [{ passo: 1, tipo: 'plano', ms: 0, texto: `Plano v1: ${desks.length} ${desks.length > 1 ? 'mesas em paralelo' : 'mesa'}, teto de ${money(action.intent.teto)} com tarifas.` }],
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
          decisions: note(state, `Mesa ${action.moeda} terminou sem acordo dentro do limite de ${money(desk.teto)}.`, 'sem_acordo', action.at),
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
          : `Mesa ${action.moeda} fechou em ${money(action.deal.total)}, mas só restavam ${money(free)}. Reserva recusada: excede em ${money(action.deal.total - free)}.`,
        ok ? 'reserva' : 'recusa', action.at),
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
        decisions: note(state, `Plano v${versao}: as outras mesas ficam como estão; a mesa ${action.moeda} renegocia com limite de ${money(teto)} (antes ${money(desk.teto)}).`,
          'renegociacao', action.at),
      };
    }
    case 'review':
      return { ...state, phase: 'revisao', decisions: note(state, `Plano v${state.versao} enviado para revisão: ${money(committed(state.ledger))} de ${money(state.intent.teto)}.`, 'revisao', action.at) };
    case 'mandate':
      if (state.mandates[action.kind] === action.hash) return state;
      return {
        ...state, mandates: { ...state.mandates, [action.kind]: action.hash },
        decisions: note(state, action.kind === 'intencao'
          ? `Mandato de intenção registrado (SHA-256 ${short(action.hash)}): pedido, teto e políticas que a equipe precisa respeitar.`
          : `Mandato do carrinho do plano v${state.versao} registrado (SHA-256 ${short(action.hash)}), ligado ao mandato de intenção.`, 'mandato', action.at),
      };
    case 'back':
      return { ...state, phase: 'mesas' };
    case 'revoke':
      return { ...state, revoked: action.value };
    case 'approve': {
      const approvedAt = new Date(action.at).toISOString();
      const mandates = { intencao: state.mandates.intencao };
      if (state.revoked) {
        return {
          ...state, phase: 'resultado', outcome: 'bloqueado', approvedAt, mandates, ledger: release(state.ledger),
          decisions: note(state, `Aceite do plano v${state.versao} bloqueado: a credencial do comprador foi revogada depois do acordo. Reservas liberadas, nada foi movimentado.`, 'bloqueio', action.at),
        };
      }
      return {
        ...state, phase: 'resultado', outcome: 'liquidado', approvedAt, mandates, ledger: confirm(state.ledger),
        decisions: note(state, `Plano v${state.versao} aprovado e liquidado na simulação: ${money(committed(state.ledger))}.`, 'aprovacao', action.at),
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
        ...state, phase: 'revisao', revoked: false, outcome: undefined, ledger, versao, mandates: { intencao: state.mandates.intencao },
        decisions: note(state, `Plano v${versao}: mesmos preços, credencial válida, reservas refeitas para nova revisão.`, 'plano', action.at),
      };
    }
    case 'reset':
      return { ...initial(state.intent), phase: 'pedido' };
  }
}

const initial = (intent: Intent): State => ({ phase: 'pedido', intent, desks: [], ledger: [], versao: 0, decisions: [], revoked: false, mandates: {} });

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
  const [record, setRecord] = useState<{ json: string; hash: string; cart: string } | null>(null);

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
        dispatch({ type: 'done', moeda: desk.moeda, deal, origem: r.modo, motivo: r.motivo, at: Date.now() });
        return;
      }
      // Sem resposta dos agentes: a mesa segue com a regra determinística, identificada na tela.
      const fallback = local();
      for (const bid of fallback.bids) {
        await wait(step, signal);
        if (signal.aborted) return;
        dispatch({ type: 'bid', moeda: desk.moeda, bid });
      }
      dispatch({ type: 'done', moeda: desk.moeda, deal: fallback.deal, origem: 'regra', at: Date.now(),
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
    dispatch({ type: 'done', moeda: desk.moeda, deal, origem: 'regra', motivo: deal ? undefined : 'Sem preço comum dentro do limite.', at: Date.now() });
  }

  function launch(desks: Desk[], intent: Intent) {
    runs.current?.abort();
    const controller = new AbortController();
    runs.current = controller;
    void Promise.all(desks.map((desk) => run(desk, intent.mode, intent.estilo, controller.signal)));
  }

  function begin(intent: Intent) {
    setRecord(null);
    dispatch({ type: 'start', intent, feeBps: scenario.bps, at: Date.now() });
    launch(intent.orders.map((order) => newDesk(order, scenario.bps)), intent);
  }

  function renegotiate(moeda: Currency) {
    const desk = state.desks.find((d) => d.moeda === moeda)!;
    const teto = nextLimit(state.ledger, state.intent.teto, desk);
    dispatch({ type: 'renegotiate', moeda, at: Date.now() });
    const controller = runs.current && !runs.current.signal.aborted ? runs.current : new AbortController();
    runs.current = controller;
    void run({ ...desk, teto, tentativa: desk.tentativa + 1, bids: [] }, state.intent.mode, state.intent.estilo, controller.signal);
  }

  function reset() {
    runs.current?.abort();
    setRecord(null);
    dispatch({ type: 'reset' });
  }

  // Mandato de intenção: registrado assim que a equipe começa, antes de qualquer acordo.
  const { startedAt, approvedAt, intent, versao, desks, phase } = state;
  const { intencao, carrinho } = state.mandates;
  useEffect(() => {
    if (phase === 'pedido' || startedAt === undefined || intencao) return;
    let live = true;
    void fingerprint(intentMandate(intent, scenario, new Date(startedAt).toISOString()))
      .then((hash) => { if (live) dispatch({ type: 'mandate', kind: 'intencao', hash, at: Date.now() }); });
    return () => { live = false; };
  }, [phase, startedAt, intencao, intent, scenario]);

  // Mandato do carrinho: os itens exatos aprovados, ligados ao mandato de intenção.
  useEffect(() => {
    if (phase !== 'resultado' || !approvedAt || !intencao || carrinho) return;
    let live = true;
    void fingerprint(cartMandate(intencao, intent.teto, versao, desks, approvedAt))
      .then((hash) => { if (live) dispatch({ type: 'mandate', kind: 'carrinho', hash, at: Date.now() }); });
    return () => { live = false; };
  }, [phase, approvedAt, intencao, carrinho, intent.teto, versao, desks]);

  // Ficha de execução com impressão digital SHA-256: montada depois dos dois mandatos, para o hash não mudar depois de aparecer.
  useEffect(() => {
    const cart = state.mandates.carrinho;
    if (state.phase !== 'resultado' || !cart) return;
    const ficha = executionRecord(state, scenario);
    let live = true;
    void fingerprint(ficha).then((hash) => { if (live) setRecord({ json: JSON.stringify(ficha, null, 2), hash, cart }); });
    return () => { live = false; };
  }, [state, scenario]);
  const shownRecord = record && record.cart === state.mandates.carrinho ? record : null;

  const busy = state.desks.some((d) => d.status === 'negociando');
  const step = { pedido: 0, mesas: 1, revisao: 2, resultado: 3 }[state.phase];

  return <>
    <PageHeader section="Mercado" title="Escritório de câmbio">Monte uma equipe de agentes: cada mesa negocia uma moeda,
      todas trabalham ao mesmo tempo e dividem um único orçamento. Você revisa o plano antes de aprovar.</PageHeader>
    <div className="office-context">
      <p><span className="status-pill positive">Simulação sem carteira</span>
        <span className="muted"> Cenário do Digital Twin v2 · rodada {scenario.seed} · tarifa {tariff(scenario.bps)}
          {scenario.origem && ` · Sepolia, bloco ${scenario.origem.bloco.toLocaleString('pt-BR')}`}</span></p>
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
            <Coordinator state={state} busy={busy} />
            <div className="office-org"><div className="office-desks">{state.desks.map((desk) => <DeskCard key={desk.moeda} desk={desk} />)}</div></div>
          </section>
          <Budget state={state} busy={busy} onRenegotiate={renegotiate} onReview={() => dispatch({ type: 'review', at: Date.now() })} onReset={reset} />
        </div>
        {state.phase === 'revisao' && <Review state={state} heading={heading} dispatch={dispatch} />}
        {state.phase === 'resultado' && <Result state={state} origem={scenario.origem} heading={heading} record={shownRecord} dispatch={dispatch} onReset={reset} />}
        {!busy && <RuleVsAi key={state.startedAt} state={state} />}
        <Timeline state={state} />
      </>}

    <details className="panel">
      <summary>Como o Escritório decide</summary>
      <ul className="link-list">
        <li>Cada mesa negocia sozinha, com o limite que recebeu. O vendedor de cada mesa tem um piso privado que a equipe não conhece.</li>
        <li>O orçamento é código, não IA: ao fechar, a mesa pede uma reserva do total com tarifa. A reserva só entra se couber no saldo; a segunda mesa a fechar já vê o saldo descontado.</li>
        <li>Se uma reserva é recusada, os acordos já reservados ficam como estão e só aquela mesa renegocia, com limite igual ao saldo que sobrou.</li>
        <li>Ninguém assina pela IA. Ao aprovar, o aceite confere de novo a credencial de cada carteira, como o contrato faz na Sepolia.</li>
      </ul>
      <p className="muted small">Na Sepolia, o aceite atômico de 100 EUR e a transferência recusada para carteira sem credencial ficam no histórico dos contratos listados na <Link href="/auditoria">auditoria</Link>. Neste exercício, os valores são simulados.</p>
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

  function apply(template: Template) {
    const budget = suggestedBudget(template.orders, scenario.bps, estilo);
    setOrders(template.orders);
    setTeto((budget / 100).toFixed(2).replace('.', ','));
    setText(intentText({ orders: template.orders, teto: budget, estilo, mode }));
    setHint(`Equipe “${template.nome}” montada: ${template.orders.length} ${template.orders.length > 1 ? 'mesas' : 'mesa'} e teto sugerido de ${money(budget)}.`);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (valid) onStart({ orders, teto: cents!, estilo, mode });
  }

  return <div className="office-setup">
    <form className="panel form office-intent" onSubmit={submit} aria-labelledby="office-intent-title">
      <h2 id="office-intent-title">O que você quer comprar</h2>
      <fieldset className="office-templates">
        <legend>Equipes prontas</legend>
        <div className="template-list">{TEMPLATES.map((template) => <button key={template.id} type="button" className="template"
          aria-pressed={JSON.stringify(orders) === JSON.stringify(template.orders)} onClick={() => apply(template)}>
          <strong>{template.nome}</strong>
          <span>{template.orders.map((o) => `${o.unidades} ${o.moeda}`).join(' + ')} · {template.descricao}</span>
        </button>)}</div>
      </fieldset>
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
    <div className="office-side">
    <section className="panel office-scenario" aria-labelledby="office-scenario">
      <h2 id="office-scenario">Cenário de origem</h2>
      <dl className="facts">
        <div><dt>Modelo</dt><dd>Digital Twin v2</dd></div>
        <div><dt>Rodada</dt><dd>{scenario.seed}</dd></div>
        <div><dt>Tarifa das mesas</dt><dd>{tariff(scenario.bps)} ({scenario.bps} bps)</dd></div>
        <div><dt>Negociações entre usuários na rodada</dt><dd>{twinTrades}</dd></div>
        <div><dt>Volume negociado na rodada</dt><dd>€ {twinVolume.toLocaleString('pt-BR')}</dd></div>
        {scenario.origem && <>
          <div><dt>Estado da Sepolia</dt><dd><a className="text-link" href={explorerLink('block', String(scenario.origem.bloco))}>Bloco
            {' '}{scenario.origem.bloco.toLocaleString('pt-BR')}</a> · {scenario.origem.fonte === 'ao_vivo' ? 'lido ao vivo' : 'registro do deploy'}</dd></div>
          <div><dt>Tarifa do contrato</dt><dd>{tariff(scenario.origem.tarifaBps)} ({scenario.origem.tarifaBps} bps)</dd></div>
          <div><dt>Ofertas reais na rodada</dt><dd>{scenario.origem.ofertas.length
            ? scenario.origem.ofertas.map((o) => `#${o.id}: ${o.unidades.toLocaleString('pt-BR')} EUR a ${money(o.preco)}`).join(' · ')
            : 'nenhuma oferta de euro aberta'}</dd></div>
        </>}
      </dl>
      {scenario.origem && <p className="muted small">Esta origem entra no mandato de intenção e na ficha. Para conferir, leia feeBps() e getOffer(id)
        no <a className="text-link" href={explorerLink('address', marketAddress)}>contrato do mercado</a> nesse bloco.</p>}
      <p className="muted small">A tarifa escolhida no Twin vale para as mesas pela regra. Com IA, vale a tarifa do contrato informada pela API.
        Teto do contrato: {tariff(twin.teto_contrato_bps)}. Preços de referência por unidade: {CURRENCIES.map((c) => `${c} ${money(DIRECT[c][1])} a ${money(DIRECT[c][0])}`).join(' · ')}.</p>
    </section>
    <section className="panel office-policies" aria-labelledby="office-policies-title">
      <h2 id="office-policies-title">Políticas da equipe</h2>
      <p className="muted small">O que cada agente pode fazer. Ao montar a equipe, elas entram no mandato de intenção e não mudam durante a negociação.</p>
      <Policies intent={{ orders, teto: cents ?? 0, estilo, mode }} />
    </section>
    </div>
  </div>;
}

const STYLE: Record<Style, string> = { firme: 'firme', equilibrado: 'equilibrado', flexivel: 'flexível' };

function Policies({ intent }: { intent: Intent }) {
  const { equipe, mesas } = teamPolicies(intent);
  return <Table caption="Políticas ativas" columns={['Escopo e limite', 'Regras']}>
    <tr><th scope="row">Equipe{' '}<span className="policy-limit">{money(equipe.teto_centavos)}</span></th>
      <td>Negocia: {equipe.quem_negocia}. Coordenador: {equipe.coordenador}. Aprovação {equipe.aprovacao}; assinatura {equipe.assinatura}.
        Gasto de IA: {equipe.gasto_ia}.</td></tr>
    {mesas.map((m) => <tr key={m.moeda}><th scope="row">Mesa {m.moeda}{' '}<span className="policy-limit">{money(m.limite_inicial_centavos)}</span></th>
      <td>{m.unidades} {m.moeda}; comprador {STYLE[m.estilo_comprador]}; até {m.lances.vendedor} lances do vendedor e {m.lances.comprador} do comprador;
        piso do vendedor {m.piso_do_vendedor}.</td></tr>)}
  </Table>;
}

// ------------------------------------------------------------------ coordenador e linha do tempo

function Coordinator({ state, busy }: { state: State; busy: boolean }) {
  const refused = state.desks.filter((d) => d.status === 'fora_do_orcamento');
  const active = state.ledger.filter((r) => r.estado === 'ativa' || r.estado === 'confirmada').length;
  let line: string;
  if (busy) line = `Acompanhando ${state.desks.filter((d) => d.status === 'negociando').length} ${state.desks.length > 1 ? 'mesas' : 'mesa'}. Cada acordo pede reserva antes de entrar no plano.`;
  else if (state.phase === 'resultado') line = state.outcome === 'bloqueado'
    ? 'O aceite conferiu a credencial de novo e recusou. Devolvi todas as reservas ao orçamento.'
    : 'Plano liquidado na simulação. Reservas confirmadas.';
  else if (refused.length) line = `Recusei a reserva da mesa ${refused.map((d) => d.moeda).join(' e ')}: passaria do teto. Os outros acordos ficam como estão.`;
  else if (state.phase === 'revisao') line = `Plano v${state.versao} aguardando a sua aprovação.`;
  else line = state.desks.some((d) => d.status === 'acordo') ? `Plano v${state.versao} cabe no teto e está pronto para revisão.` : 'Nenhum acordo coube no limite das mesas.';
  return <div className="office-coordinator" role="group" aria-label="Coordenador da equipe">
    <div className="coordinator-head"><span className="coordinator-mark" aria-hidden="true" /><strong>Coordenador</strong>
      <span className="tag">código, não IA</span></div>
    <p>{line}</p>
    <dl className="coordinator-facts">
      <div><dt>Plano</dt><dd>v{state.versao}</dd></div>
      <div><dt>Reservas ativas</dt><dd>{active}</dd></div>
      <div><dt>Saldo do teto</dt><dd>{money(available(state.ledger, state.intent.teto))}</dd></div>
      <div><dt>Mandato de intenção</dt><dd><code>{state.mandates.intencao ? short(state.mandates.intencao) : 'calculando…'}</code></dd></div>
    </dl>
    <details><summary>Políticas ativas</summary><Policies intent={state.intent} /></details>
  </div>;
}

const seconds = (ms: number) => `+${(ms / 1000).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`;

function Timeline({ state }: { state: State }) {
  return <section className="panel office-timeline" aria-labelledby="office-timeline-title">
    <h2 id="office-timeline-title">Linha do tempo do coordenador</h2>
    <ol>{state.decisions.map((d) => <li key={d.passo} className={d.tipo}>
      <time>{seconds(d.ms)}</time><span className="tag">{KIND[d.tipo]}</span><span>{d.texto}</span>
    </li>)}</ol>
    {state.ledger.length > 0 && <details>
      <summary>Reservas do orçamento ({state.ledger.length})</summary>
      <Table caption="Reservas do orçamento" columns={['Reserva', 'Mesa', 'Versão', 'Valor', 'Situação']}>
        {state.ledger.map((r) => <tr key={r.id}><th scope="row"><code>{r.id}</code></th><td>{r.moeda}</td><td>v{r.versao}</td>
          <td className="numeric">{money(r.valor)}</td><td>{r.estado}</td></tr>)}
      </Table>
    </details>}
  </section>;
}

// ------------------------------------------------------------------ regra contra IA

type Run = { origem: 'regra' | 'ia' | 'misto'; lances: number; deal?: Deal; aviso?: string };
type Comparison = { moeda: Currency; terms: DeskTerms; nash: number | null; regra: Run; ia?: Run | { erro: string } };

function metrics(t: DeskTerms, center: number | null, run: Run) {
  if (!run.deal) return null;
  const [buyer, seller] = gains(t, run.deal.preco);
  const surplus = buyer + seller;
  return { distance: center === null ? null : run.deal.preco - center, buyerShare: surplus > 0 ? buyer / surplus : null };
}

function RuleVsAi({ state }: { state: State }) {
  const [rows, setRows] = useState<Comparison[]>([]);
  const [running, setRunning] = useState(false);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  async function compare() {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setRunning(true);
    setRows([]);
    const out: Comparison[] = [];
    // Uma mesa por vez: a API aceita poucas negociações por minuto por cliente.
    for (const desk of state.desks) {
      let fee = desk.feeBps;
      let ia: Comparison['ia'];
      if (apiUrl) {
        const outcome = await negotiate(apiUrl, {
          moeda: desk.moeda, unidades: desk.unidades, teto_comprador_centavos: desk.teto, piso_vendedor_centavos: sellerFloor(desk),
          estilo_comprador: state.intent.estilo, estilo_vendedor: 'equilibrado',
        }, (event) => { if (event.tipo === 'mesa') fee = event.fee_bps; });
        if (current.signal.aborted) return;
        if ('result' in outcome) {
          const r = outcome.result;
          ia = {
            origem: r.modo, lances: r.lances,
            deal: r.acordo && r.preco_centavos ? dealAt({ unidades: desk.unidades, feeBps: fee }, r.preco_centavos) : undefined,
            aviso: r.modo === 'ia' ? undefined : 'A API usou a regra em parte ou em toda a mesa (IA sem orçamento ou com falha).',
          };
        } else ia = { erro: outcome.failure.titulo };
      }
      // Mesmos termos para os dois: mesmo limite, mesmo piso e a tarifa que a API informou.
      const t = terms(desk, fee, desk.teto, state.intent.estilo);
      const rule = ruleDeal(t);
      out.push({ moeda: desk.moeda, terms: t, nash: nash(t), regra: { origem: 'regra', lances: rule.bids.length, deal: rule.deal }, ia });
      setRows([...out]);
    }
    setRunning(false);
  }

  const runs = rows.flatMap((row) => [{ row, run: row.regra, label: 'Regra' },
    ...(row.ia && 'origem' in row.ia ? [{ row, run: row.ia, label: row.ia.origem === 'ia' ? 'IA' : 'IA (com regra)' }] : [])]);
  const average = (label: 'Regra' | 'IA') => {
    const values = runs.filter((r) => r.label === label).map((r) => metrics(r.row.terms, r.row.nash, r.run)?.distance)
      .filter((v): v is number => typeof v === 'number').map(Math.abs);
    return values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
  };
  const [ruleGap, aiGap] = [average('Regra'), average('IA')];

  return <section className="panel office-compare" aria-labelledby="office-compare-title">
    <h2 id="office-compare-title">Regra contra IA nestas mesas</h2>
    <p className="muted">Mesmas mesas, mesmos limites e mesmo piso do vendedor: uma vez pela regra determinística e outra pelos agentes de IA.
      A referência é o ponto de Nash, o preço que divide o ganho de forma mais equilibrada. É o tipo de comparação que o BIS faz no Project Logos,
      com gestores de IA e por regra num mercado simulado. Não muda o plano aprovado.</p>
    <div className="actions">
      <button type="button" className="secondary" onClick={() => void compare()} disabled={running}>
        {running ? 'Comparando…' : apiUrl ? 'Comparar regra e IA' : 'Ver a regra contra o Nash'}</button>
      <span className="muted small">{apiUrl ? `Usa ${state.desks.length} ${state.desks.length > 1 ? 'negociações' : 'negociação'} da API; ${AI_LIMITS}.`
        : 'API de IA não configurada neste ambiente: só a regra entra na comparação.'}</span>
    </div>
    {rows.length > 0 && <Table caption="Regra e IA nas mesmas mesas" columns={['Mesa', 'Quem negociou', 'Preço', 'Total', 'Lances', 'Distância do Nash', 'Ganho do comprador']}>
      {rows.flatMap((row) => {
        const lines = [{ label: 'Regra', run: row.regra as Run | { erro: string } }];
        if (row.ia) lines.push({ label: 'IA', run: row.ia });
        return lines.map(({ label, run }) => {
          if ('erro' in run) return <tr key={`${row.moeda}-${label}`}><th scope="row">{row.moeda}</th><td>IA</td><td colSpan={5}>Sem resposta: {run.erro}</td></tr>;
          const m = metrics(row.terms, row.nash, run);
          return <tr key={`${row.moeda}-${label}`}><th scope="row">{row.moeda}</th>
            <td>{run.origem === 'regra' && label === 'Regra' ? 'Regra' : run.origem === 'ia' ? 'IA' : 'IA, com a regra assumindo'}{run.aviso && <small className="muted"> {run.aviso}</small>}</td>
            <td className="numeric">{run.deal ? unit(run.deal.preco) : 'Sem acordo'}</td>
            <td className="numeric">{run.deal ? money(run.deal.total) : '—'}</td>
            <td className="numeric">{run.lances}</td>
            <td className="numeric">{m?.distance == null ? '—' : m.distance === 0 ? 'no Nash' : `${m.distance > 0 ? '+' : '−'}${money(Math.abs(m.distance))}`}</td>
            <td className="numeric">{m?.buyerShare == null ? '—' : `${Math.round(m.buyerShare * 100)}%`}</td></tr>;
        });
      })}
    </Table>}
    {rows.length > 0 && <p className="small">{rows.map((r) => `Nash da mesa ${r.moeda}: ${r.nash === null ? 'sem faixa viável' : unit(r.nash)}`).join(' · ')}.
      {ruleGap !== null && ` Distância média do Nash: regra ${money(ruleGap)} por unidade`}{aiGap !== null && `, IA ${money(aiGap)}`}{ruleGap !== null && '.'}</p>}
  </section>;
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
    <p className="muted small">Ao aprovar, este plano vira o <strong>mandato do carrinho</strong>: os itens exatos, ligados ao mandato de intenção
      {state.mandates.intencao ? <> <code>{short(state.mandates.intencao)}</code></> : ''} que você registrou no pedido.</p>
    <label className="checkbox office-revoke"><input type="checkbox" checked={state.revoked}
      onChange={(e) => dispatch({ type: 'revoke', value: e.target.checked })} />
      Simular credencial do comprador revogada entre o acordo e o aceite</label>
    <div className="actions">
      <button type="button" disabled={used > state.intent.teto} onClick={() => dispatch({ type: 'approve', at: Date.now() })}>Aprovar e simular aceite</button>
      <button type="button" className="secondary" onClick={() => dispatch({ type: 'back' })}>Voltar às mesas</button>
    </div>
  </section>;
}

function Result({ state, origem, heading, record, dispatch, onReset }: {
  state: State; origem: Scenario['origem']; heading: RefObject<HTMLHeadingElement | null>; record: { json: string; hash: string } | null;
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
      <p className="muted small">Reúne cenário, pedido, configuração das mesas, lances públicos, decisões do orçamento, os dois mandatos, aprovação e resultado.
        O piso privado de cada vendedor fica de fora.</p>
      <dl className="office-mandates">
        <div><dt>Mandato de intenção</dt><dd><code className="hash">{state.mandates.intencao ?? 'calculando…'}</code></dd></div>
        <div><dt>Mandato do carrinho (plano v{state.versao}){blocked ? ', aprovado mas não executado' : ''}</dt>
          <dd><code className="hash">{state.mandates.carrinho ?? 'calculando…'}</code></dd></div>
        <div><dt>Origem do cenário</dt><dd>{origem
          ? `Sepolia, bloco ${origem.bloco.toLocaleString('pt-BR')} (${origem.fonte === 'ao_vivo' ? 'lido ao vivo' : 'registro do deploy'}), `
            + `tarifa do contrato ${tariff(origem.tarifaBps)}, ${origem.ofertas.length ? `ofertas ${origem.ofertas.map((o) => `#${o.id}`).join(', ')}` : 'sem ofertas de euro abertas'}`
          : 'Só sintético (rodada sem estado da Sepolia)'}</dd></div>
      </dl>
      <p className="muted small">Mesma ideia dos mandatos do AP2, o protocolo de pagamentos por agentes: o pedido e o carrinho aprovado viram
        documentos separados e encadeados. Aqui eles são registrados com SHA-256 e entram na ficha; numa carteira real, quem aprova assinaria cada um.</p>
      {record ? <>
        <p>Impressão digital SHA-256: <code className="hash">{record.hash}</code></p>
        <div className="actions">
          <a className="button secondary" href={download} download={`ficha-escritorio-${record.hash.slice(0, 8)}.json`}>Baixar ficha (JSON)</a>
        </div>
        <details><summary>Ver a ficha</summary><pre>{record.json}</pre></details>
      </> : <p className="muted">Calculando a impressão digital…</p>}
    </div>
    <div className="actions">
      {blocked ? <button type="button" onClick={() => dispatch({ type: 'retry', at: Date.now() })}>Revisar de novo com credencial válida</button>
        : <Link className="button secondary" href="/auditoria">Ver evidências na auditoria</Link>}
      <button type="button" className="secondary" onClick={onReset}>Novo pedido</button>
    </div>
  </section>;
}

function executionRecord(state: State, scenario: Scenario) {
  return {
    formato: 'glina-nexus/ficha-escritorio@1',
    ambiente: 'Simulação sem carteira (dados fictícios)',
    cenario: {
      modelo: 'Digital Twin v2', rodada: scenario.seed, tarifa_bps: scenario.bps, reproduzir: twin.comando,
      origem_rede: originRecord(scenario.origem),
    },
    pedido: { ordens: state.intent.orders, teto_centavos: state.intent.teto, estilo: state.intent.estilo, negociacao: state.intent.mode },
    mesas: state.desks.map((d) => ({
      moeda: d.moeda, unidades: d.unidades, tarifa_bps: d.feeBps, origem: d.origem ?? null,
      tentativas: [...d.history, { tentativa: d.tentativa, teto: d.teto, bids: d.bids, deal: d.deal }].map((t) => ({
        tentativa: t.tentativa, limite_comprador_centavos: t.teto,
        lances: t.bids.map((b) => ({ lado: b.lado, acao: b.acao, preco_centavos: b.preco_centavos, origem: b.origem })),
        acordo: t.deal ? { preco_centavos: t.deal.preco, total_centavos: t.deal.total } : null,
      })),
    })),
    mandatos: {
      intencao: state.startedAt === undefined ? null : {
        sha256: state.mandates.intencao ?? null, documento: intentMandate(state.intent, scenario, new Date(state.startedAt).toISOString()),
      },
      carrinho: state.approvedAt && state.mandates.intencao ? {
        sha256: state.mandates.carrinho ?? null,
        documento: cartMandate(state.mandates.intencao, state.intent.teto, state.versao, state.desks, state.approvedAt),
      } : null,
    },
    orcamento: { reservas: state.ledger, decisoes: state.decisions.map((d) => ({ tipo: d.tipo, ms: d.ms, texto: d.texto })) },
    aprovacao: { versao_plano: state.versao, aprovado_em: state.approvedAt ?? null },
    resultado: { situacao: state.outcome ?? null, motivo: state.outcome === 'bloqueado' ? 'RECIPIENT_NOT_APPROVED' : null },
  };
}
