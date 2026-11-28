import Link from 'next/link';
import { CheckWindow, QuoteBoard, QuoteTicker } from '../components/guard-demo';
import { Connection } from '../components/shell';
import { routes } from '../routes';

// Números do README (verificação local de 2026-11-28). Atualize os dois juntos.
const evidence = [
  { value: '189', what: 'testes dos contratos', note: 'Fuzz e invariantes, nos perfis padrão e profundo.' },
  { value: '918', what: 'checagens matemáticas', note: 'Modelo em Z3 com provas, não vacuidade e mutações.' },
  { value: '14/14', what: 'especificações Certora', note: 'Compilam localmente. O Prover ainda não foi executado.' },
  { value: '250', what: 'testes de produto', note: 'Economia, API e interface web.' },
];
const stack = ['Solidity', 'OpenZeppelin', 'Hardhat', 'Z3', 'Certora', 'Next.js', 'FastAPI'];

export default function Home() {
  return <>
    <section className="home-hero" aria-labelledby="page-title">
      <h1 id="page-title">Toda transferência passa pelas regras do ativo</h1>
      <p className="hero-sub">Cotas de investimento e câmbio de teste negociados entre pessoas. Antes de assinar,
        você sabe se a operação passa e, se não passar, o motivo e o que fazer.</p>
      <div className="actions"><Link className="button" href="/mercado">Abrir o mercado</Link>
        <Link className="button secondary" href="/carteira">Ver minha carteira</Link></div>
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
