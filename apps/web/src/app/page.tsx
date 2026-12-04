import Link from 'next/link';
import { CheckWindow, QuoteBoard, QuoteTicker } from '../components/guard-demo';
import { Connection } from '../components/shell';
import { officePath, routes } from '../routes';

// Números do README e de docs/numeros-banca.md (reexecutados em 2026-12-03; Prover em 2026-11-29). Atualize juntos.
const evidence = [
  { value: '199', what: 'testes dos contratos', note: 'Inclui fuzz e invariantes.' },
  { value: '930', what: 'consultas ao modelo Z3', note: 'Provas, não vacuidade e mutações, mais 112 controles, sem divergência.' },
  { value: '94/161', what: 'regras provadas no Certora', note: 'Prover clássico. As demais têm contraexemplo, timeout ou sanidade sem confirmação.' },
  { value: '460', what: 'testes de produto', note: 'Economia (237), API (126) e interface web (97).' },
];
const highlights = [
  { href: officePath, kicker: 'Equipe de agentes', title: 'Escritório de câmbio',
    text: 'Duas mesas negociam ao mesmo tempo com um só orçamento. Veja o teto estourar e a equipe se ajustar.' },
  { href: '/digital-twin', kicker: 'Simulação ao vivo', title: 'Digital Twin',
    text: 'Um mercado de câmbio em miniatura. Mude a tarifa e veja quem ganha e quem perde.' },
  { href: '/mercado#mesa-ia', kicker: 'Dois agentes de IA', title: 'Mesa de negociação',
    text: 'Comprador e vendedor negociam o preço lance a lance, dentro dos limites de cada um.' },
];
const stack = ['Solidity', 'OpenZeppelin', 'Hardhat', 'Z3', 'Certora', 'Next.js', 'FastAPI'];

export default function Home() {
  return <>
    <section className="home-hero" aria-labelledby="page-title">
      <h1 id="page-title">Toda transferência passa pelas regras do ativo</h1>
      <p className="hero-sub">Cotas de investimento e câmbio de teste negociados entre pessoas. Antes de assinar,
        você sabe se a operação passa e, se não passar, o motivo e o que fazer.</p>
      <div className="actions"><Link className="button" href={officePath}>Testar o Escritório</Link>
        <Link className="button secondary" href="/mercado">Abrir o mercado</Link></div>
    </section>
    <section className="highlights" aria-labelledby="highlights-title">
      <h2 id="highlights-title" className="sr-only">Comece por aqui</h2>
      {highlights.map((item, index) => <Link key={item.href} href={item.href} className="highlight" style={{ animationDelay: `${300 + index * 90}ms` }}>
        <span className="highlight-kicker">{item.kicker}</span>
        <strong>{item.title}</strong>
        <span>{item.text}</span>
        <span className="highlight-go" aria-hidden="true">Abrir →</span>
      </Link>)}
    </section>
    <CheckWindow />
    <QuoteTicker />
    <QuoteBoard />

    <section className="evidence" aria-labelledby="evidence-title">
      <h2 id="evidence-title" className="statement">Regras provadas, não prometidas.
        <span> Cada guarda do contrato tem teste, propriedade invariante e explicação em português.</span></h2>
      <dl className="figures">
        {evidence.map((row) => <div key={row.what}>
          <dt><span className="sr-only">{row.what}: </span>{row.note}</dt>
          <dd><strong>{row.value}</strong><span aria-hidden="true">{row.what}</span></dd>
        </div>)}
      </dl>
      <p className="stack"><span>Construído com</span>{stack.map((name) => <b key={name}>{name}</b>)}</p>
      <p><Link className="text-link" href="/auditoria">Conferir contratos e relatórios na auditoria</Link></p>
    </section>

    <section className="screens" aria-labelledby="screens-title">
      <h2 id="screens-title">Telas do protótipo</h2>
      <ul className="index">
        {routes.slice(1).map((route) => <li key={route.href}><Link href={route.href}>
          <strong>{route.label}</strong><span>{route.description}</span>
        </Link></li>)}
      </ul>
    </section>
    <section className="panel connection-panel" aria-labelledby="connection-title">
      <h2 id="connection-title">Sua conexão</h2><Connection />
    </section>
  </>;
}
