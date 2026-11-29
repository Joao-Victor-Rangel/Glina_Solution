'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { explorerLink } from '../config';
import { officePath } from '../routes';
import { originQuery } from '../lib/chain-origin';
import { chainOrigin, readLiveState, realSellers, recordedState, rpcHost, type ChainState } from '../lib/sepolia-state';
import { euros, money, signedMoney, tariff, twin } from '../lib/twin-data';
import { PATIENCE_MAX, PERIODS, population, simulate, totals, type Agent, type Outcome } from '../lib/twin-model';

// Cada período tem dois passos: chegadas aparecem; depois entram no livro ou saem para o destino.
const END = 2 * (PERIODS + PATIENCE_MAX) + 6;
const LOT_X: Record<number, number> = { 10: 320, 30: 460, 100: 600 };
const MID = 240;
const DEST: Record<Outcome, { x: number; y: number; label: string }> = {
  p2p: { x: 872, y: 112, label: 'Negociaram entre si' },
  direto: { x: 872, y: 262, label: 'Canal direto da Glina' },
  saida: { x: 872, y: 404, label: 'Sem negócio' },
};
const radius = (lot: number) => (lot === 100 ? 9.5 : lot === 30 ? 6.5 : 4.5);
const SPEEDS = [1, 2, 4];

type Spot = { agent: Agent; x: number; y: number; faded: boolean };

function cluster(key: number, outcome: Outcome) {
  const hash = Math.imul(key + 1, 2654435761) >>> 0;
  const angle = ((hash % 3600) / 3600) * 2 * Math.PI;
  const spread = Math.sqrt(((hash >>> 12) % 1000) / 1000);
  return { x: DEST[outcome].x + Math.cos(angle) * spread * 92, y: DEST[outcome].y + 12 + Math.sin(angle) * spread * 36 };
}

// Com livro, todo pedido passa um passo no livro antes de sair (casando ou não).
const moveTick = (agent: Agent, book: boolean) => 2 * agent.resolve + (book ? 2 : 1);

function layout(agents: Agent[], tick: number, withBook: boolean) {
  const spots: Spot[] = [];
  const seats = new Map<number, { x: number; y: number }>();
  const arrivals = new Map<string, number>();
  const book = new Map<string, number>();
  for (const agent of agents) {
    const appear = 2 * agent.arrive;
    const move = moveTick(agent, withBook);
    const gone = move + 5;
    if (tick < appear || tick > gone) continue;
    const up = agent.side === 'compra';
    if (tick === appear) {
      const key = `${agent.side}`;
      const i = arrivals.get(key) ?? 0;
      arrivals.set(key, i + 1);
      spots.push({ agent, x: 46 + (i % 5) * 24, y: up ? MID - 28 - Math.floor(i / 5) * 24 : MID + 28 + Math.floor(i / 5) * 24, faded: false });
    } else if (tick < move) {
      const key = `${agent.side}-${agent.lot}`;
      const i = book.get(key) ?? 0;
      book.set(key, i + 1);
      const x = LOT_X[agent.lot] - 48 + (i % 5) * 24;
      const row = Math.floor(i / 5);
      const seat = { x, y: up ? MID - 28 - row * 24 : MID + 28 + row * 24 };
      seats.set(agent.id, seat);
      spots.push({ agent, ...seat, faded: false });
    } else {
      const key = agent.partner === undefined ? agent.id : Math.min(agent.id, agent.partner);
      const point = cluster(key, agent.outcome);
      const offset = agent.partner === undefined ? 0 : up ? -6 : 6;
      spots.push({ agent, x: point.x + offset, y: point.y, faded: tick >= gone });
    }
  }
  // Pares que casam neste passo: liga comprador e vendedor dentro do livro.
  const links = agents.filter((a) => a.outcome === 'p2p' && a.side === 'compra' && 2 * a.resolve + 1 === tick && withBook)
    .flatMap((a) => {
      const from = seats.get(a.id);
      const to = seats.get(a.partner!);
      return from && to ? [{ id: a.id, from, to }] : [];
    });
  return { spots, links };
}

export function TwinLab({ index, onIndex }: { index: number; onIndex: (index: number) => void }) {
  const point = twin.grade[index];
  const [mode, setMode] = useState<'p2p' | 'A'>('p2p');
  const [seed, setSeed] = useState(4012);
  const [tick, setTick] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [reduced, setReduced] = useState(false);
  const [chainState, setChainState] = useState<ChainState | null>(null);
  const [reading, setReading] = useState(false);

  const people = useMemo(() => population(seed, chainState ? realSellers(chainState) : []), [seed, chainState]);
  const base = useMemo(() => simulate(people, { p2p: false, bps: 0 }), [people]);
  const market = useMemo(() => simulate(people, { p2p: true, bps: point.bps }), [people, point.bps]);
  const shown = mode === 'A' ? base : market;

  useEffect(() => {
    const query = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    setReduced(Boolean(query?.matches));
    if (!query?.matches) setPlaying(true);
  }, []);

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setTick((t) => Math.min(t + 1, END)), 900 / speed);
    return () => clearInterval(id);
  }, [playing, speed]);

  useEffect(() => { if (tick >= END) setPlaying(false); }, [tick]);

  const restart = () => { setTick(0); setPlaying(true); };

  // Começa do estado real: tarifa do contrato e ofertas abertas viram o ponto de partida do gêmeo.
  async function toggleChain(on: boolean) {
    if (!on) { setChainState(null); restart(); return; }
    setReading(true);
    let state: ChainState;
    try {
      state = await readLiveState();
    } catch {
      state = { ...recordedState, aviso: 'O RPC público da Sepolia não respondeu. Usando o estado registrado no deploy.' };
    }
    setReading(false);
    setChainState(state);
    const at = twin.grade.findIndex((p) => p.bps === state.tarifaBps);
    if (at >= 0) onIndex(at);
    setMode('p2p');
    restart();
  }
  const withBook = mode === 'p2p';
  const settled = shown.filter((agent) => moveTick(agent, withBook) <= tick);
  const now = totals(settled);
  const reference = totals(base.filter((agent) => moveTick(agent, false) <= tick));
  const done = tick >= END;
  const period = Math.floor(tick / 2);
  const { spots, links } = layout(shown, tick, withBook);
  const fx = people.fx[Math.min(period, people.fx.length - 1)];
  const counts = { p2p: 0, direto: 0, saida: 0 } as Record<Outcome, number>;
  for (const agent of settled) counts[agent.outcome] += 1;
  const duration = reduced ? 0 : Math.round(680 / speed);

  return <section className="panel twin-lab" aria-labelledby="lab-title">
    <div className="lab-head">
      <div>
        <h2 id="lab-title">Laboratório ao vivo</h2>
        <p className="muted">Cada bolinha é um cliente com um pedido de euro. Mesma semente, mesmos clientes: só a regra muda.</p>
      </div>
      <div className="mode-switch" role="group" aria-label="Regra do mercado">
        <button type="button" aria-pressed={mode === 'A'} onClick={() => { setMode('A'); restart(); }}>A · só canal direto</button>
        <button type="button" aria-pressed={mode === 'p2p'} onClick={() => { setMode('p2p'); restart(); }}>Negociação entre usuários</button>
      </div>
    </div>

    <div className="lab-chain">
      <label className="checkbox"><input type="checkbox" checked={chainState !== null} disabled={reading}
        onChange={(event) => void toggleChain(event.target.checked)} /> Começar do estado da Sepolia</label>
      <span className="muted small">{reading ? 'Lendo o contrato do mercado na Sepolia…'
        : `Usa a tarifa do contrato e coloca as ofertas de euro abertas no livro, junto com os clientes sorteados. Lê do RPC público ${rpcHost}, sem carteira e sem chave.`}</span>
      {chainState && <ChainSummary state={chainState} agents={shown} tick={tick} withBook={withBook} />}
    </div>

    <div className="lab-controls">
      <label className="tariff-control">
        <span>Tarifa da Glina na negociação entre usuários <strong>{tariff(point.bps)}</strong> <small>({point.bps} bps · teto do contrato {tariff(twin.teto_contrato_bps)})</small></span>
        <input type="range" min={0} max={twin.grade.length - 1} step={1} value={index} disabled={mode === 'A'}
          aria-valuetext={`${tariff(point.bps)} (${point.bps} bps)`}
          onChange={(event) => { onIndex(Number(event.target.value)); restart(); }} />
      </label>
      <div className="lab-buttons">
        <button type="button" className="secondary" onClick={() => (done ? restart() : setPlaying(!playing))}>
          {done ? 'Rodar de novo' : playing ? 'Pausar' : 'Continuar'}</button>
        <button type="button" className="secondary" onClick={() => { setTick(END); setPlaying(false); }} disabled={done}>Ir para o fim</button>
        <button type="button" className="secondary" onClick={() => { setSeed((s) => s + 1); restart(); }}>Outros clientes</button>
        <button type="button" className="secondary speed" aria-label={`Velocidade ${speed}x`}
          onClick={() => setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length])}>{speed}×</button>
      </div>
    </div>

    <div className="lab-stage">
      <svg viewBox="0 0 1000 470" role="img" aria-labelledby="lab-svg-title" style={{ ['--move' as string]: `${duration}ms` }}>
        <title id="lab-svg-title">{`Período ${Math.min(period + 1, PERIODS)} de ${PERIODS}: ${counts.p2p} clientes negociaram entre si, ${counts.direto} usaram o canal direto e ${counts.saida} ficaram sem negócio.`}</title>
        <g className="lab-frame">
          <rect x="18" y="40" width="150" height="400" rx="14" />
          <text x="34" y="66">Chegam</text>
          <rect x="232" y="40" width="470" height="400" rx="14" className={mode === 'A' ? 'off' : ''} />
          <text x="248" y="66">Livro entre usuários</text>
          <text x="686" y="66" textAnchor="end" className="hint">compradores ↑ · vendedores ↓</text>
          <line x1="248" x2="686" y1={MID} y2={MID} className="mid" />
          {Object.entries(LOT_X).map(([lot, x]) => <text key={lot} x={x} y={424} textAnchor="middle" className="lot">lote de {lot} €</text>)}
          {[390, 530].map((x) => <line key={x} x1={x} x2={x} y1={84} y2={408} className="mid" />)}
          {mode === 'A' && <text x="467" y="300" textAnchor="middle" className="hint">Fechado em A: todo pedido vai direto para a Glina</text>}
          {(Object.keys(DEST) as Outcome[]).map((key) => <g key={key}>
            <rect x="752" y={DEST[key].y - 72} width="236" height="132" rx="14" className={`dest ${key}`} />
            <text x="768" y={DEST[key].y - 48}>{DEST[key].label}</text>
            <text x="972" y={DEST[key].y - 48} textAnchor="end" className="count">{counts[key]}</text>
          </g>)}
          <path d="M172 240 H226 M706 240 C 730 240 730 120 748 120 M706 240 H748 M706 240 C 730 240 730 400 748 400" className="flow" />
        </g>
        {links.map(({ id, from, to }) => <g key={`${tick}-${id}`} className="match">
          <line x1={from.x} y1={from.y} x2={to.x} y2={to.y} />
          <circle cx={(from.x + to.x) / 2} cy={(from.y + to.y) / 2} r="7" className="spark" />
        </g>)}
        {spots.map(({ agent, x, y, faded }) => <g key={agent.id} className="agent" style={{ transform: `translate(${x}px, ${y}px)`, opacity: faded ? 0 : 1 }}>
          <circle r={radius(agent.lot)} className={agent.real ? 'real' : agent.potential ? 'novo' : agent.side} />
        </g>)}
      </svg>
      <div className="lab-clock" aria-live="off">
        <span>{period < PERIODS ? `Período ${period + 1} de ${PERIODS}` : done ? 'Rodada concluída' : 'Fechando pedidos pendentes'}</span>
        <span>EUR/BRL {fx.toLocaleString('pt-BR', { minimumFractionDigits: 4, maximumFractionDigits: 4 })}</span>
        <span className="progress" aria-hidden="true"><span style={{ width: `${Math.min(100, (tick / END) * 100)}%` }} /></span>
      </div>
    </div>

    <ul className="lab-legend" aria-label="Legenda">
      <li><i className="dot compra" /> Cliente que compra euro</li>
      <li><i className="dot venda" /> Cliente que vende euro</li>
      <li><i className="dot novo" /> Potencial novo cliente (só entra se achar preço)</li>
      <li><i className="dot sizes" /> Tamanho = lote de 10, 30 ou 100 €</li>
      {chainState && <li><i className="dot real" /> Oferta real aberta na Sepolia</li>}
    </ul>

    <div className="lab-kpis" aria-live="polite" aria-atomic="false">
      <Kpi label="Margem da Glina" value={money(now.margin)} delta={mode === 'p2p' ? now.margin - reference.margin : undefined}
        official={mode === 'p2p' ? signedMoney(point.margem) : undefined} done={done} />
      <Kpi label="Benefício dos clientes" value={money(now.benefit)} delta={mode === 'p2p' ? now.benefit - reference.benefit : undefined}
        official={mode === 'p2p' ? signedMoney(point.utilidade) : undefined} done={done} />
      <Kpi label="Volume negociado entre usuários" value={euros(now.volumeP2P)}
        official={mode === 'p2p' ? euros(point.volume_p2p) : undefined} done={done} />
      <Kpi label="Novos clientes atendidos" value={now.newServed.toLocaleString('pt-BR')}
        official={mode === 'p2p' ? point.atendidos.toLocaleString('pt-BR', { maximumFractionDigits: 1 }) : undefined} done={done} />
    </div>
    <p className="muted small">Esta rodada roda no seu navegador com uma réplica simplificada do modelo. “Experimento” mostra a média oficial de {twin.n_avaliacao} trajetórias do modelo em Python na mesma tarifa, como diferença contra A quando aplicável.</p>
    {mode === 'p2p' && <div className="actions twin-office-link"><Link className="button"
      href={{ pathname: officePath, query: { semente: seed, bps: point.bps, ...(chainState ? originQuery(chainOrigin(chainState)) : {}) } }}>Montar equipe com esta rodada</Link>
      <span className="muted small">Leva a rodada {seed} e a tarifa de {tariff(point.bps)}{chainState
        ? <>, com o bloco {chainState.bloco.toLocaleString('pt-BR')} da Sepolia e as ofertas reais,</> : ''} para o Escritório de câmbio.</span></div>}
  </section>;
}

function ChainSummary({ state, agents, tick, withBook }: { state: ChainState; agents: Agent[]; tick: number; withBook: boolean }) {
  const eur = state.ofertas.filter((o) => o.moeda === 'EUR');
  const others = state.ofertas.length - eur.length;
  const fate = (agent: Agent) => (moveTick(agent, withBook) > tick ? 'ainda no livro'
    : agent.outcome === 'p2p' ? `casou com um comprador no período ${agent.resolve + 1}`
      : agent.outcome === 'direto' ? 'foi ao canal direto' : 'saiu sem negócio: nenhum comprador pagou o preço pedido');
  const last = state.ultimoNegocio;
  return <div className="chain-summary" aria-live="polite">
    <p><span className={`status-pill ${state.fonte === 'ao_vivo' ? 'positive' : 'warning'}`}>{state.fonte === 'ao_vivo' ? 'Lido ao vivo' : 'Registro do deploy'}</span>
      {' '}Bloco {state.bloco.toLocaleString('pt-BR')} · tarifa do contrato {tariff(state.tarifaBps)} ·{' '}
      <a className="text-link" href={explorerLink('address', state.mercado)}>contrato do mercado</a></p>
    {state.aviso && <p className="muted small">{state.aviso}</p>}
    {eur.length ? <ul>{eur.map((offer) => {
      const lots = agents.filter((agent) => agent.real === `#${offer.id}`);
      return <li key={offer.id}>Oferta #{offer.id}: {offer.unidades.toLocaleString('pt-BR')} EUR a {money(offer.preco / 100, 2)} por unidade.
        {' '}{lots.map((agent) => `Lote de ${agent.lot} € ${fate(agent)}`).join('; ')}.</li>;
    })}</ul> : <p>Nenhuma oferta de euro aberta agora. O gêmeo roda só com os clientes sorteados.</p>}
    {others > 0 && <p className="muted small">{others} {others > 1 ? 'ofertas' : 'oferta'} de outras moedas ficam de fora: este gêmeo modela o euro.</p>}
    {last && <p className="muted small">Último negócio registrado: {last.unidades} {last.moeda} a {money(last.preco / 100, 2)} por unidade, no bloco {last.bloco.toLocaleString('pt-BR')}.
      O câmbio do gêmeo continua sintético (EUR/BRL começa em 6,00).</p>}
  </div>;
}

function Kpi({ label, value, delta, official, done }: { label: string; value: string; delta?: number; official?: string; done: boolean }) {
  return <div className="kpi">
    <span className="kpi-label">{label}</span>
    <strong className="kpi-value">{value}</strong>
    {delta !== undefined && <span className="kpi-delta">{signedMoney(delta)} contra A{done ? '' : ' até aqui'}</span>}
    {official && <span className="kpi-official">Experimento: {official}</span>}
  </div>;
}
