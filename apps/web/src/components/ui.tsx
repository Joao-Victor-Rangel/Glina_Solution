import type { ReactNode } from 'react';
import { explorerLink } from '../config';
import type { Explanation } from '../lib/explanations';
import type { useTransaction } from './session';

// `section` fica na assinatura por compatibilidade; o novo visual não usa sobretítulo.
export function PageHeader({ title, children }: { section: string; title: string; children: ReactNode }) {
  return <header className="page-heading">
    <h1 id="page-title">{title}</h1>
    <p className="lede">{children}</p>
  </header>;
}

export function Panel({ title, children }: { title: string; children: ReactNode }) {
  return <section className="panel"><h2>{title}</h2>{children}</section>;
}

export function ExplanationCard({ entry, technical = false }: { entry: Explanation; technical?: boolean }) {
  return <article className={`explanation ${entry.severidade === 'info' ? 'positive' : 'warning'}`}>
    <h3>{entry.titulo}</h3>
    <p>{entry.explicacao}</p>
    <p><strong>O que fazer.</strong> {entry.acao_sugerida}</p>
    {technical && <details><summary>Detalhes técnicos</summary><p><code>{entry.codigo}</code> · {entry.quem_resolve}</p></details>}
  </article>;
}

export function Explorer({ kind, value }: { kind: 'tx' | 'address'; value: string }) {
  const link = explorerLink(kind, value);
  return <>{link ? <a href={link}>Ver no explorador</a> : <span>Explorador indisponível para esta rede</span>}
    <code className="hash">{value}</code></>;
}

export function TransactionFeedback({ transaction: tx }: { transaction: ReturnType<typeof useTransaction> }) {
  return <div aria-live="polite" className="transaction">
    {tx.busy && <p>{tx.pending ? 'Aguardando confirmação na rede.' : 'Confira a solicitação na carteira.'}</p>}
    {tx.pending && <div><Explorer kind="tx" value={tx.pending} /></div>}
    {tx.receipt && <div className="receipt">
      <h3>{tx.receipt.success ? 'Transação confirmada' : 'Transação não concluída'}</h3>
      <Explorer kind="tx" value={tx.receipt.hash} />
      {tx.receipt.failure && <ExplanationCard entry={tx.receipt.failure} technical />}
    </div>}
    {tx.error && <ExplanationCard entry={tx.error} technical />}
  </div>;
}

export function Table({ caption, columns, children }: { caption: string; columns: string[]; children: ReactNode }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
    <table><caption className="sr-only">{caption}</caption>
      <thead><tr>{columns.map((name) => <th key={name} scope="col">{name}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}
