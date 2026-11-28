import Link from 'next/link';
import { Connection } from '../components/shell';
import { Panel } from '../components/ui';

const paths = [
  ['/carteira', 'Carteira', 'Consulte seus ativos e verifique uma transferência.'],
  ['/mercado', 'Mercado', 'Compare valores e negocie moedas de teste.'],
  ['/compliance', 'Compliance', 'Consulte as regras dos ativos e as permissões de gestão.'],
  ['/lastro', 'Lastro', 'Veja as reservas atestadas e a situação da emissão.'],
  ['/digital-twin', 'Digital Twin', 'Explore os efeitos simulados da negociação entre usuários.'],
  ['/auditoria', 'Auditoria', 'Confira contratos, versões e evidências reproduzíveis.'],
  ['/explicacoes', 'Explicações', 'Busque um motivo e descubra como agir.'],
];

export default function Home() {
  return <>
    <section className="hero" aria-labelledby="page-title">
      <div>
        <p className="eyebrow">Ambiente financeiro verificável</p>
        <h1 id="page-title">Cotas e câmbio com regras claras</h1>
        <p>O Glina Nexus é um protótipo para movimentar cotas de investimento fictícias e negociar moedas de teste. As regras são verificadas na rede e cada bloqueio vem com uma explicação e uma ação possível.</p>
        <div className="actions"><Link className="button" href="/mercado">Abrir o mercado</Link>
          <Link className="button secondary" href="/carteira">Ver minha carteira</Link></div>
      </div>
      <div className="hero-art" aria-hidden="true"><i /><i /><i /><i /><span>G</span></div>
    </section>
    <Panel title="Sua conexão"><Connection /></Panel>
    <section className="section-space"><h2>Explore o Glina Nexus</h2><div className="card-grid">
      {paths.map(([href, label, description]) => <Link className="nav-card" key={href} href={href}>
        <strong>{label} <span aria-hidden="true">↗</span></strong><span>{description}</span>
      </Link>)}
    </div></section>
  </>;
}
