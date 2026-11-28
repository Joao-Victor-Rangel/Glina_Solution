'use client';

import { useState } from 'react';
import twin from '../data/twin.json';
import { number } from '../lib/format';
import { PageHeader, Panel, Table } from './ui';

type Paired = (typeof twin.resumo)[number];
const pairings = ['B-A', 'C-A', 'C-B'];
const labels: Record<string, string> = {
  margem_liquida_brl: 'Margem líquida da instituição (R$)',
  receita_primaria_brl: 'Receita do canal direto (R$)',
  recebimentos_primarios_brl: 'Recebimentos do canal direto (R$)',
  receita_tarifa_brl: 'Receita de tarifas (R$)',
  custos_variaveis_brl: 'Custos variáveis (R$)',
  chegadas_latentes: 'Necessidades de câmbio geradas',
  candidatos: 'Potenciais novos clientes',
  admitidos: 'Clientes admitidos',
  novos_clientes: 'Novos clientes',
  novos_primario: 'Novos clientes que usaram o canal direto',
  novos_p2p: 'Novos clientes que negociaram entre si',
  novos_saidas: 'Novos clientes que saíram sem negociar',
  saidas: 'Saídas sem negociação',
  migracoes: 'Migrações do canal direto',
  volume_migrado_eur: 'Volume migrado (EUR)',
  margem_primaria_deslocada_brl: 'Margem deslocada do canal direto (R$)',
  volume_p2p_eur: 'Volume entre usuários (EUR)',
  volume_primario_eur: 'Volume no canal direto (EUR)',
  taxa_preenchimento: 'Pedidos atendidos',
  taxa_preenchimento_p2p: 'Pedidos atendidos entre usuários',
  espera_media_periodos: 'Espera média (períodos)',
  spread_efetivo_fracao: 'Diferença efetiva de preço',
  beneficio_medio_p2p_brl: 'Benefício médio por negociação entre usuários (R$)',
  utilidade_usuarios_brl: 'Benefício total dos usuários (R$)',
  hhi_volume: 'Concentração do volume (HHI)',
  tarifa_fixa: 'Tarifa de B',
  elasticidade: 'Sensibilidade à economia',
  volatilidade: 'Volatilidade do câmbio',
  taxa_chegada: 'Ritmo de chegada de clientes',
  penalidade: 'Penalidade máxima no resgate',
  penalidade_maxima: 'Penalidade máxima no resgate',
  spread_compra: 'Diferença de preço na compra direta',
  spread_recompra: 'Diferença de preço na recompra',
  volatilidade_alta: 'Volatilidade alta',
  poucos_clientes_novos: 'Poucos clientes novos',
  liquidez_vendedora_baixa: 'Poucas ofertas de venda',
  spread_baixo: 'Diferença baixa no preço direto',
};
const fractional = new Set(['taxa_preenchimento', 'taxa_preenchimento_p2p', 'spread_efetivo_fracao']);
const fractionalParams = new Set(['tarifa_fixa', 'volatilidade', 'penalidade', 'penalidade_maxima', 'spread_compra', 'spread_recompra']);
const percent = (value: string) => `${number(Number(value) * 100)}%`;
const label = (key: string) => labels[key] ?? key.replaceAll('_', ' ');
const parameterValue = (parameter: string, value: string) => fractionalParams.has(parameter) ? percent(value) : number(value);

function display(value: string, metric: string, difference = false) {
  if (fractional.has(metric)) return difference ? `${number(Number(value) * 100)} p.p.` : percent(value);
  if (metric === 'hhi_volume') return Number(value).toLocaleString('pt-BR', { maximumFractionDigits: 5 });
  return number(value);
}

export default function Twin() {
  const parameters = [...new Set(twin.sensibilidade.map((row) => row.parametro))];
  const stresses = [...new Set(twin.estresse.map((row) => row.estresse))];
  const [parameter, setParameter] = useState(parameters[0]);
  const values = [...new Set(twin.sensibilidade.filter((row) => row.parametro === parameter).map((row) => row.valor))];
  const [value, setValue] = useState(values[0]);
  const [stress, setStress] = useState(stresses[0]);
  const calibrated = twin.calibracao.find(({ selecionada }) => selecionada === 'True');
  const limit = Math.max(...twin.calibracao.map((row) => Number(row.tarifa_fracao)));
  const main = ['margem_liquida_brl', 'utilidade_usuarios_brl', 'volume_p2p_eur', 'volume_primario_eur', 'novos_clientes'];
  const central = twin.resumo.filter(({ metrica }) => main.includes(metrica));
  const sample = twin.resumo[0]?.n;
  const sensitivity = twin.sensibilidade.filter((row) => row.parametro === parameter && row.valor === value);
  const stressed = twin.estresse.filter((row) => row.estresse === stress);
  return <>
    <PageHeader section="Simulação econômica" title="Digital Twin">Compare como diferentes regras de negociação afetam a instituição e quem precisa comprar ou vender moeda.</PageHeader>
    <p className="notice warning"><strong>Dados 100% sintéticos.</strong> A simulação usa clientes e cotações fictícios. Os resultados dependem das hipóteses do experimento.</p>
    <div className="card-grid three">
      <Panel title="A · Compra e resgate diretos"><p>As operações usam apenas o canal da instituição.</p></Panel>
      <Panel title="B · Negociação com tarifa fixa"><p>As pessoas podem negociar entre si com uma tarifa fixa.</p></Panel>
      <Panel title="C · Tarifa calibrada"><p>Na calibração, C escolheu {calibrated ? percent(calibrated.tarifa_fracao) : '—'} do valor de referência negociado.</p></Panel>
    </div>
    <Panel title="Resultado no cenário central">
      <p>C busca apenas a margem da instituição no horizonte simulado, sem contar o valor futuro de novos clientes. A grade de tarifas para em {percent(String(limit))}. No cenário central, C reproduziu A, com volume zero entre usuários. B aumentou o benefício dos usuários e reduziu a margem da instituição.</p>
      <p>Valores médios por trajetória. Cada diferença compara as mesmas {sample} trajetórias em dois cenários. O intervalo de confiança de 95% indica a incerteza da diferença estimada.</p>
      <ScenarioTable rows={central} caption="Médias e diferenças pareadas no cenário central" />
      <details><summary>Ver todas as métricas do cenário central</summary>
        <ScenarioTable rows={twin.resumo} caption="Todas as métricas do cenário central" />
      </details>
    </Panel>
    <Panel title="Sensibilidade a mudanças nos parâmetros">
      <div className="form-grid filters">
        <label>Parâmetro<select value={parameter} onChange={(event) => {
          const key = event.target.value;
          setParameter(key);
          setValue(twin.sensibilidade.find((row) => row.parametro === key)!.valor);
        }}>{parameters.map((key) => <option value={key} key={key}>{label(key)}</option>)}</select></label>
        <label>Valor testado<select value={value} onChange={(event) => setValue(event.target.value)}>
          {values.map((key) => <option value={key} key={key}>{parameterValue(parameter, key)}</option>)}</select></label>
      </div>
      {sensitivity[0] && <p>Tarifa mantida em C: {percent(sensitivity[0].tarifa_c_fracao)}.</p>}
      <ScenarioTable rows={sensitivity} caption="Médias e diferenças na análise de sensibilidade" />
    </Panel>
    <Panel title="Testes de estresse">
      <label>Cenário de estresse<select value={stress} onChange={(event) => setStress(event.target.value)}>
        {stresses.map((key) => <option value={key} key={key}>{label(key)}</option>)}</select></label>
      {stressed[0] && <>
        <p>Tarifa mantida em C: {percent(stressed[0].tarifa_c_fracao)}.</p>
        <details><summary>Parâmetros alterados</summary><dl className="facts">
          {Object.entries(JSON.parse(stressed[0].alteracoes) as Record<string, number>).map(([key, item]) =>
            <div key={key}><dt>{label(key)}</dt><dd>{parameterValue(key, String(item))}</dd></div>)}
        </dl></details>
      </>}
      <ScenarioTable rows={stressed} caption="Médias e diferenças no teste de estresse selecionado" />
    </Panel>
    <details className="panel"><summary>Grade usada para calibrar a tarifa de C</summary>
      <Table caption="Calibração da tarifa" columns={['Tarifa testada', 'Margem média (R$)', 'Trajetórias', 'Usada em C']}>
        {twin.calibracao.map((row) => <tr key={row.tarifa_fracao}><th scope="row">{percent(row.tarifa_fracao)}</th>
          <td>{number(row.margem_media_brl)}</td><td>{row.n}</td><td>{row.selecionada === 'True' ? 'Sim' : '—'}</td></tr>)}
      </Table>
    </details>
  </>;
}

function ScenarioTable({ rows, caption }: { rows: Paired[]; caption: string }) {
  const byMetric = new Map<string, Map<string, Paired>>();
  for (const row of rows) {
    if (!byMetric.has(row.metrica)) byMetric.set(row.metrica, new Map());
    byMetric.get(row.metrica)!.set(row.comparacao, row);
  }
  return <Table caption={caption} columns={['Métrica', 'A', 'B', 'C', 'B − A [IC 95%]', 'C − A [IC 95%]', 'C − B [IC 95%]']}>
    {[...byMetric].map(([metric, comparisons]) => {
      const b = comparisons.get('B-A');
      const c = comparisons.get('C-A');
      const means = [b?.media_origem, b?.media_destino, c?.media_destino];
      return <tr key={metric}><th scope="row">{label(metric)}</th>
        {means.map((value, index) => <td className="numeric" key={index}>{value === undefined ? '—' : display(value, metric)}</td>)}
        {pairings.map((name) => {
          const row = comparisons.get(name);
          return <td className="numeric" key={name}>{row ? <>
            {display(row.media, metric, true)}<br /><small>[{display(row.ic95_inf, metric, true)} a {display(row.ic95_sup, metric, true)}]</small>
          </> : '—'}</td>;
        })}
      </tr>;
    })}
  </Table>;
}
