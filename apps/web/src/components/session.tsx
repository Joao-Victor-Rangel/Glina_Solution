'use client';

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { getAddress, type Address, type Hash } from 'viem';
import { chain, isDemo, validChain } from '../config';
import { clients, transact, type Call, type Clients, type Receipt } from '../lib/chain';
import { explainFailure, type Explanation } from '../lib/explanations';

type Session = {
  network?: number; account?: Address; available: boolean; connected: boolean; clients?: Clients;
  connect: () => Promise<void>; switchNetwork: () => Promise<void>; message?: Explanation;
  revision: number; refresh: () => void;
};
const SessionContext = createContext<Session | null>(null);

export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error('Sessão indisponível');
  return session;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [connection, setConnection] = useState<{ clients: Clients; account?: Address; network?: number }>();
  const [message, setMessage] = useState<Explanation>();
  const [revision, setRevision] = useState(0);
  const refresh = () => setRevision((value) => value + 1);

  useEffect(() => {
    if (isDemo || !window.ethereum) return;
    const provider = window.ethereum;
    const current = clients(provider);
    setConnection({ clients: current });
    let active = true;
    let request = 0;
    async function sync() {
      const id = ++request;
      try {
        const [accounts, network] = await Promise.all([current.wallet.getAddresses(), current.wallet.getChainId()]);
        if (active && id === request) {
          setConnection({ clients: current, account: accounts[0] ? getAddress(accounts[0]) : undefined, network });
          setMessage(undefined);
        }
      } catch (error) {
        if (active && id === request) {
          setConnection({ clients: current });
          setMessage(explainFailure(error));
        }
      }
    }
    const changed = () => {
      setConnection({ clients: current });
      void sync();
    };
    const disconnected = () => {
      request++;
      setConnection({ clients: current });
    };
    provider.on?.('accountsChanged', changed);
    provider.on?.('chainChanged', changed);
    provider.on?.('connect', changed);
    provider.on?.('disconnect', disconnected);
    void sync();
    return () => {
      active = false;
      provider.removeListener?.('accountsChanged', changed);
      provider.removeListener?.('chainChanged', changed);
      provider.removeListener?.('connect', changed);
      provider.removeListener?.('disconnect', disconnected);
    };
  }, []);

  async function connect() {
    if (!connection) return;
    try {
      const [accounts, network] = await Promise.all([
        connection.clients.wallet.requestAddresses(), connection.clients.wallet.getChainId(),
      ]);
      setConnection({ ...connection, account: accounts[0] ? getAddress(accounts[0]) : undefined, network });
      setMessage(undefined);
    } catch (error) {
      setMessage(explainFailure(error));
    }
  }

  async function switchNetwork() {
    if (!connection || !validChain) return;
    try {
      await connection.clients.wallet.switchChain({ id: chain.id });
      setConnection((value) => value && { ...value, network: chain.id });
      setMessage(undefined);
    } catch (error) {
      setMessage(explainFailure(error));
    }
  }

  const ready = validChain && connection?.network === chain.id;
  return <SessionContext.Provider value={{
    account: connection?.account, network: connection?.network, available: !!connection,
    connected: ready && !!connection?.account, clients: ready ? connection?.clients : undefined,
    connect, switchNetwork, message, revision, refresh,
  }}>{children}</SessionContext.Provider>;
}

export function useTransaction() {
  const session = useSession();
  const inProgress = useRef(false);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<Hash>();
  const [receipt, setReceipt] = useState<Receipt>();
  const [error, setError] = useState<Explanation>();

  async function send(call: Call, verify?: () => Promise<void>) {
    if (!session.clients || !session.account || inProgress.current) return;
    inProgress.current = true;
    setBusy(true);
    setPending(undefined);
    setReceipt(undefined);
    setError(undefined);
    try {
      const result = await transact(session.clients, session.account, call, setPending, verify);
      setReceipt(result);
      setPending(undefined);
      session.refresh();
    } catch (failure) {
      setError(explainFailure(failure));
    } finally {
      inProgress.current = false;
      setBusy(false);
    }
  }

  return { busy, pending, receipt, error, send };
}

export function useReading<T>(load: (() => Promise<T>) | undefined, key: string): { data?: T; error?: Explanation } {
  const [result, setResult] = useState<{ key: string; data?: T; error?: Explanation }>();

  useEffect(() => {
    if (!load) return;
    let active = true;
    load().then(
      (data) => { if (active) setResult({ key, data }); },
      (error: unknown) => { if (active) setResult({ key, error: explainFailure(error) }); },
    );
    return () => { active = false; };
    // A chave é a identidade completa da consulta, incluindo a revisão dos dados.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, !!load]);

  return load && result?.key === key ? result : {};
}
