'use client';

import { useState, type ReactNode } from 'react';
import { annuity, breakEven, money, signedMoney, tariff, twin, withValue } from '../lib/twin-data';
import { Table } from './ui';

const PAD = { left: 64, right: 18, top: 18, bottom: 34 };
const MAX_BPS = twin.teto_contrato_bps;

function ticks(low: number, high: number, count = 4) {
  const raw = (high - low) / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw)!;
  const out = [];
  for (let v = Math.ceil(low / step) * step; v <= high + 1e-9; v += step) out.push(Math.round(v));
  return out;
}

const signed = (v: number) => `${v < 0 ? '−' : ''}${Math.abs(v).toLocaleString('pt-BR')}`;

type Point = { bps: number; y: number; lo?: number; hi?: number };

export function LineChart({ points, domain, selected, title, reference, describe, wide = false }: {
  points: Point[]; domain: [number, number]; selected: number; title: string; reference: string;
  describe: (point: Point) => ReactNode; wide?: boolean;
}) {
  const W = wide ? 1040 : 600;
  const H = wide ? 280 : 250;
  const sx = (bps: number) => PAD.left + (bps / MAX_BPS) * (W - PAD.left - PAD.right);
  const [hover, setHover] = useState<number | null>(null);
  const sy = (v: number) => PAD.top + ((domain[1] - v) / (domain[1] - domain[0])) * (H - PAD.top - PAD.bottom);
  const line = points.map((p, i) => `${i ? 'L' : 'M'}${sx(p.bps).toFixed(1)} ${sy(p.y).toFixed(1)}`).join(' ');
  const band = points[0].lo === undefined ? '' :
    points.map((p, i) => `${i ? 'L' : 'M'}${sx(p.bps).toFixed(1)} ${sy(p.hi!).toFixed(1)}`).join(' ') + ' ' +
    [...points].reverse().map((p) => `L${sx(p.bps).toFixed(1)} ${sy(p.lo!).toFixed(1)}`).join(' ') + ' Z';
  const focus = points[hover ?? selected];
  const showTip = hover !== null;
  return <figure className="chart">
    <figcaption>{title}</figcaption>
    <div className="chart-box">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. ${reference} na linha zero.`}
        onPointerLeave={() => setHover(null)}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          const bps = ((event.clientX - box.left) / box.width * W - PAD.left) / (W - PAD.left - PAD.right) * MAX_BPS;
          let best = 0;
          points.forEach((p, i) => { if (Math.abs(p.bps - bps) < Math.abs(points[best].bps - bps)) best = i; });
          setHover(best);
        }}>
        {ticks(domain[0], domain[1]).map((v) => <g key={v} className="grid">
          <line x1={PAD.left} x2={W - PAD.right} y1={sy(v)} y2={sy(v)} className={v === 0 ? 'zero' : ''} />
          <text x={PAD.left - 8} y={sy(v) + 4} textAnchor="end">{signed(v)}</text>
        </g>)}
        {[0, 50, 100, 150, 200].map((bps) => <text key={bps} className="axis" x={sx(bps)} y={H - 10} textAnchor="middle">{tariff(bps)}</text>)}
        {domain[0] <= 0 && domain[1] >= 0 && <text className="ref" x={W - PAD.right} y={sy(0) - 6} textAnchor="end">{reference}</text>}
        {band && <path d={band} className="band" />}
        <path d={line} className="series" />
        <line x1={sx(points[selected].bps)} x2={sx(points[selected].bps)} y1={PAD.top} y2={H - PAD.bottom} className="selected" />
        <circle cx={sx(points[selected].bps)} cy={sy(points[selected].y)} r="5" className="marker" />
        {showTip && <>
          <line x1={sx(focus.bps)} x2={sx(focus.bps)} y1={PAD.top} y2={H - PAD.bottom} className="crosshair" />
          <circle cx={sx(focus.bps)} cy={sy(focus.y)} r="5" className="marker hover" />
        </>}
      </svg>
      {showTip && <div className="tooltip" style={{ left: `${(sx(focus.bps) / W) * 100}%` }}>
        <strong>{tariff(focus.bps)} ({focus.bps} bps)</strong>{describe(focus)}
      </div>}
    </div>
  </figure>;
}

export function TariffDilemma({ index }: { index: number }) {
  const grade = twin.grade;
  const zero = grade[0];
  const cap = grade[grade.length - 1];
  const point = grade[index];
  return <>
    <p className="chart-lede">Subir a tarifa até o teto do contrato recupera só <strong>{money(cap.margem - zero.margem)}</strong> dos <strong>{money(-zero.margem)}</strong> de margem
      que a Glina deixa de ganhar quando os clientes passam a negociar entre si. Do outro lado, os clientes ficam <strong>{money(cap.utilidade)}</strong> melhor
      mesmo na tarifa máxima. Na tarifa escolhida ({tariff(point.bps)}): margem {signedMoney(point.margem)}, clientes {signedMoney(point.utilidade)}.</p>
    <div className="chart-pair">
      <LineChart title="Margem da Glina contra A (R$ por trajetória, com IC 95%)" reference="A · só canal direto"
        domain={[-2750, 250]} selected={index}
        points={grade.map((p) => ({ bps: p.bps, y: p.margem, lo: p.margem_ic[0], hi: p.margem_ic[1] }))}
        describe={(p) => <><span>Margem contra A: {signedMoney(p.y)}</span><span>IC 95%: {money(p.lo!)} a {money(p.hi!)}</span></>} />
      <LineChart title="Benefício dos clientes contra A (R$ por trajetória)" reference="A · só canal direto"
        domain={[-250, 3750]} selected={index}
        points={grade.map((p) => ({ bps: p.bps, y: p.utilidade }))}
        describe={(p) => <span>Benefício contra A: {signedMoney(p.y)}</span>} />
    </div>
  </>;
}

export function ValueCalculator({ index }: { index: number }) {
  const [perCycle, setPerCycle] = useState(15);
  const [rho, setRho] = useState(0.7);
  const grade = twin.grade;
  const point = grade[index];
  const values = grade.map((p) => withValue(p, perCycle, rho));
  const result = values[index];
  const needed = breakEven(point, rho);
  const low = Math.min(-500, ...values);
  const high = Math.max(500, ...values);
  const span = high - low;
  const ahead = result >= 0;
  return <>
    <p className="chart-lede">A negociação entre usuários traz clientes que o canal direto não atende. Se cada um deles continuar gerando receita,
      a conta muda. Ajuste quanto um novo cliente rende por ciclo e quantos ficam de um ciclo para o outro.</p>
    <div className="calculator">
      <div className="calculator-controls">
        <label>Receita por ciclo de cada novo cliente <strong>{money(perCycle)}</strong>
          <input type="range" min={0} max={80} step={1} value={perCycle} onChange={(e) => setPerCycle(Number(e.target.value))} /></label>
        <label>Retenção de um ciclo para o outro <strong>{Math.round(rho * 100)}%</strong>
          <input type="range" min={0.3} max={0.95} step={0.05} value={rho} onChange={(e) => setRho(Number(e.target.value))} /></label>
        <div className="presets" role="group" aria-label="Cenários do experimento">
          {twin.cenarios.map((c) => <button type="button" key={c.nome} className="chip" aria-pressed={perCycle === c.valor && Math.abs(rho - c.retencao) < 1e-9}
            onClick={() => { setPerCycle(c.valor); setRho(c.retencao); }}>{c.descricao}</button>)}
        </div>
        <p className="muted small">Cada novo cliente vale hoje {money(perCycle * annuity(rho), 2)}: {twin.anuidade.horizonte} ciclos, desconto de {twin.anuidade.desconto * 100}% por ciclo.</p>
      </div>
      <div className={`verdict ${ahead ? 'ahead' : 'behind'}`}>
        <span className="verdict-label">{ahead ? '↑ Supera A' : '↓ Fica abaixo de A'} na tarifa de {tariff(point.bps)}</span>
        <strong>{signedMoney(result)}</strong>
        <span>por trajetória, somando margem e valor futuro de {point.atendidos.toLocaleString('pt-BR')} novos clientes atendidos.</span>
        <span className="verdict-needed">Empata com A a partir de <strong>{money(needed, 2)}</strong> por ciclo com {Math.round(rho * 100)}% de retenção.</span>
      </div>
    </div>
    <LineChart wide title="Margem + valor futuro dos novos clientes, contra A (R$ por trajetória)" reference="empata com A"
      domain={[Math.floor((low - span * 0.08) / 100) * 100, Math.ceil((high + span * 0.08) / 100) * 100]} selected={index}
      points={grade.map((p, i) => ({ bps: p.bps, y: values[i] }))}
      describe={(p) => <span>Contra A: {signedMoney(p.y)}</span>} />
  </>;
}

const PARAMETERS: Record<string, [string, (v: number) => string]> = {
  spread_compra: ['Spread da compra direta', (v) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`],
  spread_venda: ['Spread da recompra direta', (v) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`],
  penalidade: ['Multa no resgate antecipado', (v) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`],
  custo_primario_brl: ['Custo de cada operação direta', (v) => money(v, 2)],
  custo_p2p_brl: ['Custo de cada negociação entre usuários', (v) => money(v, 2)],
  elasticidade: ['Sensibilidade dos clientes ao preço', (v) => v.toLocaleString('pt-BR')],
  volatilidade: ['Volatilidade do câmbio', (v) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`],
  taxa_chegada: ['Ritmo de chegada de clientes', (v) => `${v.toLocaleString('pt-BR')}×`],
  chegada_venda: ['Vendedores por período', (v) => v.toLocaleString('pt-BR')],
  peso_vendedor: ['Fatia do ganho que fica com o vendedor', (v) => `${Math.round(v * 100)}%`],
};

export function Sensitivity() {
  const [hover, setHover] = useState<string | null>(null);
  const central = twin.grade.find((p) => p.bps === twin.sensibilidade.bps)!.margem;
  const model = twin.sensibilidade.modelo as unknown as Record<string, number>;
  const groups = Object.keys(PARAMETERS).map((key) => {
    const rows = twin.sensibilidade.linhas.filter((r) => r.parametro === key).sort((a, b) => a.valor - b.valor);
    return { key, low: rows[0], high: rows[rows.length - 1] };
  }).filter((g) => g.low && g.high)
    .sort((a, b) => Math.abs(b.high.margem - b.low.margem) - Math.abs(a.high.margem - a.low.margem));
  const all = groups.flatMap((g) => [g.low.margem, g.high.margem, central]);
  const min = Math.min(...all) - 150;
  const max = Math.min(0, Math.max(...all) + 150);
  const width = 1040;
  const left = 300;
  const right = 20;
  const row = 34;
  const sx2 = (v: number) => left + ((v - min) / (max - min)) * (width - left - right);
  const height = groups.length * row + 44;
  const active = groups.find((g) => g.key === hover);
  return <>
    <p className="chart-lede">Cada linha muda uma hipótese do modelo, com a tarifa no teto de {tariff(twin.sensibilidade.bps)}. A linha vertical é o cenário central
      ({signedMoney(central)} de margem contra A). Quanto mais longa a linha, mais aquela hipótese decide o resultado.</p>
    <ul className="lab-legend" aria-label="Legenda">
      <li><i className="dot compra" /> Valor menor testado</li>
      <li><i className="dot venda" /> Valor maior testado</li>
    </ul>
    <div className="chart-box">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Sensibilidade da margem contra A a cada hipótese do modelo" onPointerLeave={() => setHover(null)}>
        {ticks(min, max, 4).map((v) => <g key={v} className="grid">
          <line x1={sx2(v)} x2={sx2(v)} y1={10} y2={height - 26} />
          <text x={sx2(v)} y={height - 8} textAnchor="middle">{signed(v)}</text>
        </g>)}
        <line x1={sx2(central)} x2={sx2(central)} y1={6} y2={height - 26} className="selected" />
        {groups.map((g, i) => {
          const y = 26 + i * row;
          const [name] = PARAMETERS[g.key];
          return <g key={g.key} className={`tornado-row ${hover === g.key ? 'on' : ''}`} onPointerEnter={() => setHover(g.key)}>
            <rect x={0} y={y - row / 2} width={width} height={row} className="hit" />
            <text x={left - 12} y={y + 4} textAnchor="end" className="label">{name}</text>
            <line x1={sx2(g.low.margem)} x2={sx2(g.high.margem)} y1={y} y2={y} className="span-line" />
            <circle cx={sx2(g.low.margem)} cy={y} r="6" className="compra" />
            <circle cx={sx2(g.high.margem)} cy={y} r="6" className="venda" />
          </g>;
        })}
      </svg>
      {active && <div className="tooltip static">
        <strong>{PARAMETERS[active.key][0]}</strong>
        <span>Cenário central: {PARAMETERS[active.key][1](model[active.key])}</span>
        {[active.low, active.high].map((r) => <span key={r.valor}>{PARAMETERS[active.key][1](r.valor)}: margem {signedMoney(r.margem)} (IC {money(r.margem_ic[0])} a {money(r.margem_ic[1])}),
          clientes {signedMoney(r.utilidade)}</span>)}
      </div>}
    </div>
    <details>
      <summary>Ver a sensibilidade em tabela</summary>
      <Table caption={`Margem e benefício dos clientes contra A, com tarifa de ${tariff(twin.sensibilidade.bps)}`}
        columns={['Hipótese', 'Valor', 'Margem contra A', 'IC 95%', 'Clientes contra A']}>
        {groups.flatMap((g) => [g.low, g.high].map((r) => <tr key={`${g.key}-${r.valor}`}>
          <th scope="row">{PARAMETERS[g.key][0]}</th><td>{PARAMETERS[g.key][1](r.valor)}</td>
          <td className="numeric">{signedMoney(r.margem)}</td><td className="numeric">{money(r.margem_ic[0])} a {money(r.margem_ic[1])}</td>
          <td className="numeric">{signedMoney(r.utilidade)}</td></tr>))}
      </Table>
    </details>
  </>;
}
