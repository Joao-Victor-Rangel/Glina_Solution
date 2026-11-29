'use client';

import Link from 'next/link';
import { useState } from 'react';
import { officePath } from '../routes';
import { euros, GOALS, recommend, signedMoney, tariff, twin, type Goal, type GradePoint } from '../lib/twin-data';
import { Table } from './ui';

const ORDER: Goal[] = ['margem', 'valor', 'total', 'utilidade', 'volume'];
const ROWS: { label: string; value: (p: GradePoint) => number; format: (v: number) => string }[] = [
  { label: 'Margem da Glina contra A', value: (p) => p.margem, format: (v) => signedMoney(v) },
  { label: 'Ganho dos clientes contra A', value: (p) => p.utilidade, format: (v) => signedMoney(v) },
  { label: 'Volume entre usuários', value: (p) => p.volume_p2p, format: euros },
  { label: 'Novos clientes atendidos', value: (p) => p.atendidos, format: (v) => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 }) },
];

/** Recomendação de tarifa por objetivo e restrição, sobre a grade oficial do experimento v2. */
export function FeeAdvisor({ index, onIndex }: { index: number; onIndex: (index: number) => void }) {
  const [goal, setGoal] = useState<Goal>('margem');
  const [floor, setFloor] = useState(90);
  const pick = recommend(goal, floor / 100);
  const current = twin.grade[index];
  const same = pick.index === index;

  function apply() {
    onIndex(pick.index);
    document.getElementById('lab-title')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  }

  return <section className="panel twin-advisor" aria-labelledby="advisor">
    <h2 id="advisor">Recomendação de tarifa</h2>
    <p className="muted">Escolha o que otimizar e quanto proteger os clientes. O gêmeo percorre as {twin.grade.length} tarifas do experimento,
      de 0 a {tariff(twin.teto_contrato_bps)}, e aponta a melhor que respeita a restrição. É o mesmo desenho das simulações que
      recomendam parâmetros de protocolos financeiros: objetivo explícito, restrição explícita e incerteza à mostra.</p>
    <fieldset className="advisor-goals">
      <legend>Otimizar</legend>
      <div className="mode-switch">{ORDER.map((key) => <button key={key} type="button" aria-pressed={goal === key} onClick={() => setGoal(key)}>
        {GOALS[key].label}</button>)}</div>
    </fieldset>
    <label className="tariff-control advisor-floor">
      <span>Proteger os clientes: ganho de pelo menos <strong>{floor}%</strong> do maior ganho da grade <small>({signedMoney(pick.floorValue)} contra A)</small></span>
      <input type="range" min={0} max={100} step={5} value={floor} onChange={(e) => setFloor(Number(e.target.value))}
        aria-valuetext={`${floor}% do maior ganho dos clientes`} />
    </label>
    <div className="advisor-result" aria-live="polite">
      <div className="advisor-pick"><span>Tarifa recomendada</span><strong>{tariff(pick.point.bps)}</strong><small>{pick.point.bps} bps</small></div>
      <div>
        <p>Para <strong>{GOALS[goal].label.toLowerCase()}</strong>{floor > 0 ? `, com os clientes ficando com pelo menos ${floor}% do maior ganho` : ''},
          a melhor tarifa da grade é {tariff(pick.point.bps)}.
          {pick.binding ? ` Sem a proteção aos clientes, seria ${tariff(pick.unconstrained.bps)}: a restrição está decidindo.` : ' A proteção aos clientes não muda a escolha.'}</p>
        {pick.ties ? <p className="notice warning">Incerteza: com 95% de confiança, a margem entre {pick.ties[0]} e {pick.ties[1]} bps não se distingue da
          margem da tarifa recomendada. Dentro dessa faixa, a escolha é de política, não de estatística.</p>
          : goal === 'margem' ? null : <p className="muted small">O experimento publica intervalo de confiança só para a margem.
            Para este objetivo, trate diferenças pequenas entre tarifas vizinhas com cautela.</p>}
      </div>
    </div>
    <Table caption={`Tarifa recomendada contra a do laboratório (${tariff(current.bps)})`}
      columns={['Resultado (média de 64 trajetórias)', `Recomendada (${tariff(pick.point.bps)})`, `No laboratório (${tariff(current.bps)})`, 'Diferença']}>
      {ROWS.map((row) => {
        const diff = row.value(pick.point) - row.value(current);
        return <tr key={row.label}><th scope="row">{row.label}</th><td className="numeric">{row.format(row.value(pick.point))}</td>
          <td className="numeric">{row.format(row.value(current))}</td>
          <td className="numeric">{same ? '—' : row.label.startsWith('Volume') ? `${diff < 0 ? '−' : '+'}${euros(Math.abs(diff))}`
            : row.label.startsWith('Novos') ? `${diff < 0 ? '−' : '+'}${Math.abs(diff).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}` : signedMoney(diff)}</td></tr>;
      })}
    </Table>
    <div className="actions">
      <button type="button" onClick={apply} disabled={same}>{same ? 'Já aplicada no laboratório' : 'Aplicar no laboratório'}</button>
      <Link className="button secondary" href={{ pathname: officePath, query: { bps: pick.point.bps } }}>Testar no Escritório com {tariff(pick.point.bps)}</Link>
    </div>
    <p className="muted small">Valor dos novos clientes no cenário V2: R$ 15 por ciclo mantido, retenção de 70%. Margem e ganho são diferenças
      contra A, por trajetória. Dados sintéticos.</p>
  </section>;
}
