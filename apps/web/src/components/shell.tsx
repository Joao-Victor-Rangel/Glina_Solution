'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { chain, demoLabel, invalidAddresses, isDemo, validChain } from '../config';
import { SessionProvider, useSession } from './session';
import { ExplanationCard } from './ui';

export const routes = [
  { href: '/', label: 'Início', description: 'Conheça o projeto e escolha uma operação.' },
  { href: '/carteira', label: 'Carteira', description: 'Consulte seus ativos e verifique uma transferência.' },
  { href: '/mercado', label: 'Mercado', description: 'Compare valores e negocie moedas de teste.' },
  { href: '/compliance', label: 'Compliance', description: 'Consulte as regras dos ativos e as permissões de gestão.' },
  { href: '/lastro', label: 'Lastro', description: 'Veja as reservas atestadas e a situação da emissão.' },
  { href: '/digital-twin', label: 'Digital Twin', description: 'Explore os efeitos simulados da negociação entre usuários.' },
  { href: '/auditoria', label: 'Auditoria', description: 'Confira contratos, versões e evidências reproduzíveis.' },
  { href: '/explicacoes', label: 'Explicações', description: 'Busque um motivo e descubra como agir.' },
] as const;

export function Connection() {
  const session = useSession();
  return <div className="connection">
    <dl className="facts">
      <div><dt>Ambiente</dt><dd>{isDemo ? 'Demonstração local' : 'Contratos configurados'}</dd></div>
      <div><dt>Carteira</dt><dd>{isDemo ? 'Carteira de teste simulada' : session.account ?
        <code className="hash">{session.account}</code> : 'Desconectada'}</dd></div>
      <div><dt>Rede</dt><dd>{isDemo ? 'Simulação local' : session.network === chain.id ? chain.name :
        session.network ? `Rede ${session.network} · esperada: ${chain.name}` : `Aguardando conexão · ${chain.name}`}</dd></div>
    </dl>
    {!isDemo && <WalletControls />}
  </div>;
}

function WalletControls() {
  const session = useSession();
  return <>
    <div className="actions">
      {!session.account && session.available && <button onClick={() => void session.connect()}>Conectar carteira</button>}
      {validChain && session.network !== undefined && session.network !== chain.id &&
        <button onClick={() => void session.switchNetwork()}>Usar {chain.name}</button>}
    </div>
    {!session.available && <p>Abra esta página em um navegador com MetaMask para acessar a rede.</p>}
    {session.message && <ExplanationCard entry={session.message} />}
  </>;
}

export function RequireConnection({ account = false }: { account?: boolean }) {
  return <section className="notice"><p>{account
    ? `Conecte sua carteira na rede ${chain.name} para continuar.`
    : `Abra a rede ${chain.name} na sua carteira para consultar os contratos.`}</p><WalletControls /></section>;
}

function Frame({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { account, network } = useSession();
  return <>
    <a className="skip" href="#conteudo">Pular para o conteúdo</a>
    <header className="site-header">
      <div className="header-inner">
        <Link href="/" className="brand"><span className="brand-mark" aria-hidden="true">G</span> Glina Nexus</Link>
        <Link className="header-action" href="/carteira">Minha carteira <span aria-hidden="true">↗</span></Link>
      </div>
      <nav aria-label="Menu principal" className="nav">
        {routes.map((route) => <Link key={route.href} href={route.href}
          aria-current={pathname === route.href ? 'page' : undefined}>{route.label}</Link>)}
      </nav>
    </header>
    <main id="conteudo" tabIndex={-1} className="container">
      {isDemo && <aside className="environment"><strong>{demoLabel}</strong><span>Operações simuladas, sem envio à rede.</span></aside>}
      {!isDemo && !validChain && <p className="notice">Identificador de rede inválido. Revise a configuração da aplicação.</p>}
      {!isDemo && invalidAddresses.length > 0 &&
        <p className="notice">Revise os endereços configurados para {invalidAddresses.join(', ')}.</p>}
      <div key={`${network ?? ''}:${account ?? ''}`}>{children}</div>
    </main>
    <footer className="site-footer"><div><span>Glina Nexus</span><span>Protótipo com ativos de teste</span></div></footer>
  </>;
}

export function Shell({ children }: { children: ReactNode }) {
  return <SessionProvider><Frame>{children}</Frame></SessionProvider>;
}
