'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { chain, demoLabel, invalidAddresses, isDemo, validChain } from '../config';
import { routes } from '../routes';
import { SessionProvider, useSession } from './session';
import { ExplanationCard } from './ui';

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

export function WalletControls() {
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
    <a className="skip-link" href="#conteudo">Pular para o conteúdo</a>
    {isDemo && <aside className="environment"><div><strong>{demoLabel}</strong>
      <span>Operações simuladas, sem envio à rede.</span></div></aside>}
    <header className="site-header">
      <div className="header-inner">
        <Link href="/" className="brand" aria-current={pathname === '/' ? 'page' : undefined}>
          <span className="brand-mark" aria-hidden="true" />Glina<span className="brand-sub">Nexus</span></Link>
        <nav aria-label="Menu principal" className="nav">
          {routes.slice(1).map((route) => <Link key={route.href} href={route.href}
            aria-current={pathname === route.href ? 'page' : pathname.startsWith(`${route.href}/`) ? 'location' : undefined}>{route.label}</Link>)}
        </nav>
      </div>
    </header>
    <main id="conteudo" tabIndex={-1} className="container">
      {!isDemo && !validChain && <p className="notice">Identificador de rede inválido. Revise a configuração da aplicação.</p>}
      {!isDemo && invalidAddresses.length > 0 &&
        <p className="notice">Revise os endereços configurados para {invalidAddresses.join(', ')}.</p>}
      <div key={`${network ?? ''}:${account ?? ''}`}>{children}</div>
    </main>
    <footer className="site-footer"><div>
      <span><strong>Glina Nexus</strong> é um protótipo com ativos de teste, feito para o Hacklab Glina 2026.</span>
      <a href="https://github.com/Joao-Victor-Rangel/Glina_Solution">Código no GitHub</a>
    </div></footer>
  </>;
}

export function Shell({ children }: { children: ReactNode }) {
  return <SessionProvider><Frame>{children}</Frame></SessionProvider>;
}
