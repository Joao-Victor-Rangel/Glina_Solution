'use client';

import { useState } from 'react';
import { catalogErrors, explainRevert, reasons, type Explanation } from '../lib/explanations';
import { ExplanationCard, PageHeader, Panel } from './ui';

const searchable = [...reasons, ...catalogErrors];
const normalize = (value: string) => value.normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();

export default function Help() {
  const [query, setQuery] = useState('');
  const [data, setData] = useState('');
  const [entry, setEntry] = useState<Explanation>();
  const matches = searchable.filter((item) => normalize([
    item.codigo, item.titulo, item.explicacao, item.acao_sugerida, item.quem_resolve,
  ].join(' ')).includes(normalize(query.trim())));
  return <>
    <PageHeader section="Ajuda e próximos passos" title="Central de explicações">Encontre o motivo de um bloqueio e veja como continuar.</PageHeader>
    <Panel title="Interpretar dados de uma falha">
      <form className="form" onSubmit={(event) => { event.preventDefault(); setEntry(explainRevert(data)); }}>
        <label>Dados da falha em hexadecimal<textarea rows={2} value={data} maxLength={514} autoComplete="off"
          spellCheck={false} placeholder="0x…" onChange={(event) => { setData(event.target.value); setEntry(undefined); }} required /></label>
        <button>Explicar falha</button>
      </form>
      <div aria-live="polite">{entry && <ExplanationCard entry={entry} technical />}</div>
    </Panel>
    <Panel title="Buscar no catálogo">
      <label>Código ou palavra<input type="search" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
      <p role="status">{matches.length} {matches.length === 1 ? 'resultado' : 'resultados'}</p>
      {!matches.length && <p>Tente buscar pelo código da falha ou por um termo como “saldo”.</p>}
      <div className="card-grid">{matches.map((match) => <ExplanationCard key={match.codigo} entry={match} technical />)}</div>
    </Panel>
  </>;
}
