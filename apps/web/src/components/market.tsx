'use client';

import Link from 'next/link';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Address } from 'viem';
import { addresses, apiUrl, isDemo, tradedCurrencies } from '../config';
import { demoDate, demoFeeBps, demoMarketOffers, demoRefs } from '../data/demo';
import pricing from '../data/preco-exemplo.json';
import { read } from '../lib/chain';
import { abis } from '../lib/contracts';
import { explainFailure, explainNamedError, OperationError, type Explanation } from '../lib/explanations';
import { brl, dateTime, readUnits, units } from '../lib/format';
import { cancelled, comparison, effectiveFeeTooHigh, executed, marketContract, marketData, marketReferences, open,
  orderStatus, proposalAmounts, referenceBlockWindow,
  type Offer, type Proposal, type TradedCurrency } from '../lib/market';
import { officePath } from '../routes';
import NegotiationPanel, { type Deal } from './negotiation';
import { WalletControls } from './shell';
import { useReading, useSession, useTransaction } from './session';
import { ExplanationCard, PageHeader, Panel, Table, TransactionFeedback } from './ui';

const uint128 = (1n << 128n) - 1n;
const day = 86_400n;
const demoDuration = 90n * day;

function expiryDays(text: string, maxTtl: bigint) {
  const days = readUnits(text, 0);
  const duration = (days ?? 0n) * day;
  return duration > 0n && duration <= maxTtl ? duration : undefined;
}

function ownership(owner?: Address, account?: Address) {
  return !!owner && owner.toLowerCase() === account?.toLowerCase();
}

type Mode = 'simulacao' | 'sepolia';

export default function Market() {
  const session = useSession();
  const transaction = useTransaction();
  // Sem escolha explícita, quem chega sem carteira cai na simulação e quem tem carteira, na Sepolia.
  const [chosen, setChosen] = useState<Mode>();
  const mode: Mode = isDemo ? 'simulacao' : chosen ?? (session.available ? 'sepolia' : 'simulacao');
  const demo = mode === 'simulacao';
  const [offerPage, setOfferPage] = useState(0n);
  const [proposalPage, setProposalPage] = useState(0n);
  const [demoOffers, setDemoOffers] = useState<Offer[]>(() => demoMarketOffers.map((offer) => ({
    ...offer, status: open, expiry: demoDate + 7n * day,
  })));
  const [demoProposals, setDemoProposals] = useState<Proposal[]>([]);
  const [selected, setSelected] = useState<Offer>();
  const [reviewing, setReviewing] = useState<Proposal>();
  const [demoResult, setDemoResult] = useState('');
  const [error, setError] = useState<Explanation>();
  const feedbackRef = useRef<HTMLDivElement>(null);
  // Leva a pessoa até o resultado do que acabou de fazer; com a revisão aberta, o foco já fica nela.
  useEffect(() => {
    if ((demoResult && !reviewing) || error) feedbackRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
  }, [demoResult, error, reviewing]);
  const rpc = session.reader;
  const live = !demo && !!rpc && !!addresses.SecondaryMarket;
  const view = useReading(live ? () => marketData(rpc!, session.account, offerPage, proposalPage) : undefined,
    `${session.revision}:${offerPage}:${proposalPage}`);
  const references = useReading(live ? () => marketReferences(rpc!) : undefined, String(session.revision));
  const data = view.data;
  const offers = demo ? demoOffers : data?.offers;
  const proposals = demo ? demoProposals : data?.proposals;
  const ttl = demo ? demoDuration : data?.maxTtl;
  const canSign = demo || session.connected;
  const feeBps = demo ? demoFeeBps : data?.feeBps;

  function choose(next: Mode) {
    setChosen(next);
    setSelected(undefined);
    setReviewing(undefined);
    setError(undefined);
    setDemoResult('');
  }

  /** Leva o acordo da mesa de negociação para a simulação: oferta do vendedor e proposta do comprador. */
  function simulateDeal(deal: Deal) {
    const offerId = BigInt(demoOffers.length + 1);
    const quantity = BigInt(deal.unidades) * 100n;
    const price = BigInt(deal.preco_centavos);
    const offer: Offer = { id: offerId, currency: deal.moeda, quantity, ask: price, expiry: demoDate + 7n * day, status: open };
    const { gross, fee } = proposalAmounts(quantity, price, demoFeeBps);
    const proposal: Proposal = { id: BigInt(demoProposals.length + 1), offer, price, maxFee: fee,
      expiry: demoDate + day, status: open, gross, fee };
    setDemoOffers((rows) => [offer, ...rows]);
    setDemoProposals((rows) => [proposal, ...rows]);
    choose('simulacao');
    setReviewing(proposal);
    setDemoResult(`Acordo dos agentes levado para a simulação: oferta #${offerId} do vendedor e proposta #${proposal.id} ` +
      'do comprador pelo preço acordado. Revise abaixo e simule o aceite como vendedor.');
  }

  function refresh() {
    setSelected(undefined);
    setReviewing(undefined);
    session.refresh();
  }

  async function expires(duration: bigint) {
    const block = await rpc!.getBlock();
    return block.timestamp + duration;
  }

  async function publish(currency: TradedCurrency, quantity: bigint, ask: bigint, duration: bigint) {
    setError(undefined);
    if (demo) {
      setDemoOffers((rows) => [{ id: BigInt(rows.length + 1), currency, quantity, ask,
        expiry: demoDate + duration, status: open }, ...rows]);
      setDemoResult('Oferta publicada na simulação.');
    } else {
      try {
        await transaction.send({ ...marketContract(), functionName: 'postOffer',
          args: [addresses[currency], quantity, ask, await expires(duration)] });
      } catch (failure) {
        setError(explainFailure(failure));
      }
    }
  }

  async function propose(offer: Offer, price: bigint, maxFee: bigint, duration: bigint) {
    setError(undefined);
    if (demo) {
      const { gross, fee } = proposalAmounts(offer.quantity, price, demoFeeBps);
      const proposal: Proposal = { id: BigInt(demoProposals.length + 1), offer, price, maxFee,
        expiry: demoDate + duration, status: open, gross, fee };
      setDemoProposals((rows) => [proposal, ...rows]);
      setDemoResult(`Proposta #${proposal.id} enviada. Agora troque de lado: como vendedor, revise e simule o aceite abaixo.`);
      setSelected(undefined);
      setReviewing(proposal);
      return;
    }
    try {
      await transaction.send({ ...marketContract(), functionName: 'submitProposal',
        args: [offer.id, offer.hash, price, maxFee, await expires(duration), offer.commitments] });
    } catch (failure) {
      setError(explainFailure(failure));
    }
  }

  function approve(token: Address, amount: bigint) {
    void transaction.send({ address: token, abi: abis.currency, functionName: 'approve', args: [addresses.SecondaryMarket, amount] });
  }

  function cancel(item: Offer | Proposal) {
    setError(undefined);
    const proposal = 'offer' in item;
    if (!demo) {
      void transaction.send({ ...marketContract(), functionName: proposal ? 'cancelProposal' : 'cancelOffer', args: [item.id, item.hash] });
      return;
    }
    if (proposal) {
      setDemoProposals((rows) => rows.map((row) => row.id === item.id ? { ...row, status: cancelled } : row));
    } else {
      setDemoOffers((rows) => rows.map((row) => row.id === item.id ? { ...row, status: cancelled } : row));
      setDemoProposals((rows) => rows.map((row) => row.offer.id === item.id && row.status === open ? { ...row, status: 5 } : row));
    }
    setSelected(undefined);
    setReviewing(undefined);
    setDemoResult('Cancelamento registrado na simulação.');
  }

  async function accept(proposal: Proposal) {
    setError(undefined);
    if (demo) {
      if (proposal.fee > proposal.maxFee) {
        setError(explainNamedError('FeeAboveMax'));
        return;
      }
      setDemoOffers((rows) => rows.map((offer) => offer.id === proposal.offer.id ? { ...offer, status: executed } : offer));
      setDemoProposals((rows) => rows.map((row) => row.id === proposal.id ? { ...row, status: executed } :
        row.offer.id === proposal.offer.id && row.status === open ? { ...row, status: 5 } : row));
      setDemoResult(`Negociação concluída na simulação. Numa única liquidação, o comprador recebeu ` +
        `${units(proposal.offer.quantity)} ${proposal.offer.currency} e pagou ${brl(proposal.gross + proposal.fee)}: ` +
        `${brl(proposal.gross)} ao vendedor e ${brl(proposal.fee)} de tarifa. Na Sepolia, o contrato confere as regras ` +
        'de novo e move as três partes juntas, ou nenhuma.');
      setReviewing(undefined);
      return;
    }
    await transaction.send({ ...marketContract(), functionName: 'acceptProposal', args: [proposal.id, proposal.hash] }, async () => {
      const [gross, fee] = await read<readonly [bigint, bigint]>(rpc!, {
        ...marketContract(), functionName: 'quote', args: [proposal.id],
      });
      if (gross !== proposal.gross || fee !== proposal.fee) {
        throw new OperationError({
          ...explainNamedError('ProposalTermsMismatch'), titulo: 'O custo foi atualizado',
          explicacao: 'O custo da negociação mudou desde a consulta.',
          acao_sugerida: 'Atualize o mercado e confira o novo total antes de aceitar.',
        });
      }
    });
  }

  const activeOffer = offers?.some((offer) => selected && selected.id === offer.id && selected.hash === offer.hash &&
    offer.status === open && (demo || offer.commitments)) ? selected : undefined;
  const activeProposal = proposals?.find((proposal) =>
    reviewing && reviewing.id === proposal.id && reviewing.hash === proposal.hash && proposal.status === open);
  const step = demoOffers.some((offer) => offer.status === executed) && !activeProposal ? 4
    : demoProposals.some((proposal) => proposal.status === open) ? 3 : activeOffer ? 2 : 1;

  function restart() {
    setDemoOffers(demoMarketOffers.map((offer) => ({ ...offer, status: open, expiry: demoDate + 7n * day })));
    setDemoProposals([]);
    choose('simulacao');
  }

  const feedback = <div aria-live="polite" ref={feedbackRef}>
    {demoResult && <p className="notice positive">{demoResult}</p>}
    {error && <ExplanationCard entry={error} technical />}
  </div>;
  return <>
    <PageHeader section="Câmbio entre usuários" title="Mercado">Veja ofertas de EUR, USD e GBP de teste e confira o custo total antes de negociar.</PageHeader>
    <p className="notice office-callout"><strong>Precisa de mais de uma moeda?</strong> No Escritório, uma equipe de agentes negocia
      várias mesas ao mesmo tempo com um só orçamento. <Link className="text-link" href={officePath}>Montar equipe no Escritório</Link></p>
    {!isDemo && <div className="mode-switch" role="group" aria-label="Como usar o mercado">
      <button type="button" aria-pressed={mode === 'simulacao'} onClick={() => choose('simulacao')}>
        <strong>Simulação sem carteira</strong><span>Oferta, proposta e aceite no navegador</span></button>
      <button type="button" aria-pressed={mode === 'sepolia'} onClick={() => choose('sepolia')}>
        <strong>Sepolia ao vivo</strong><span>Ofertas reais; assinar exige MetaMask</span></button>
    </div>}
    {demo && <section className="notice guide" aria-labelledby="guia">
      <h2 id="guia">Negociação completa em quatro passos</h2>
      <ol className="steps">
        {['Escolha uma oferta', 'Envie sua proposta', 'Simule o aceite do vendedor', 'Negociação concluída'].map((label, index) =>
          <li key={label} className={index + 1 < step ? 'done' : index + 1 === step ? 'current' : undefined}
            aria-current={index + 1 === step ? 'step' : undefined}>{label}</li>)}
      </ol>
      <p className="muted">Você faz os dois lados: compra como comprador e aceita como vendedor. Para ver uma recusa
        explicada, proponha tarifa máxima de R$ 0,00. {!isDemo && 'Tudo roda no seu navegador: nada é enviado à Sepolia.'}
        {!isDemo && apiUrl && <> Prefere ver dois agentes de IA negociando? <a href="#mesa-ia">Ir para a mesa de negociação</a>.</>}</p>
      {step === 4 && <div className="actions"><button type="button" className="secondary" onClick={restart}>Recomeçar a simulação</button></div>}
    </section>}
    {!demo && !addresses.SecondaryMarket && <p className="notice">Configure o endereço do mercado para consultar ofertas.</p>}
    {!demo && !session.connected && <section className="notice">
      <p>Você está vendo o mercado real na Sepolia em modo leitura. Para publicar, propor ou aceitar, conecte uma
        carteira na rede Sepolia. Sem carteira, use a <button type="button" className="link" onClick={() => choose('simulacao')}>simulação</button>.</p>
      <WalletControls />
    </section>}
    {live && <div className="actions page-actions"><button className="secondary" onClick={refresh} disabled={transaction.busy}>Atualizar mercado</button></div>}
    {!demo && view.error && <ExplanationCard entry={view.error} />}
    {live && !data && !view.error && <p role="status">Consultando ofertas e propostas…</p>}
    <Panel title={demo ? '1 · Ofertas de venda' : 'Ofertas e histórico'}>
      {demo && step === 1 && <p className="muted">Clique em “Fazer proposta” em uma oferta para comprar como comprador.</p>}
      {offers && (offers.length ? <div className="market-cards">
        {offers.map((offer) => {
          const own = ownership(offer.seller, session.account);
          return <article className="order-card" key={String(offer.id)}>
            <h3>{units(offer.quantity)} {offer.currency}</h3>
            <p className="muted">Oferta #{String(offer.id)} · {orderStatus[offer.status]}</p>
            <dl className="facts"><div><dt>Preço mínimo por unidade</dt><dd>{brl(offer.ask)}</dd></div>
              <div><dt>Validade</dt><dd>{dateTime(offer.expiry)}</dd></div></dl>
            {offer.status === open && <div className="actions">
              {!own && <button className="secondary" disabled={!canSign || transaction.busy || (!demo && !offer.commitments)}
                aria-label={`Fazer proposta para ${offer.currency}, oferta ${offer.id}`}
                onClick={() => { setSelected(offer); setError(undefined); }}>Fazer proposta</button>}
              {own && offer.token && offer.allowance !== undefined && offer.allowance < offer.quantity &&
                <button className="secondary" disabled={transaction.busy} onClick={() => approve(offer.token!, offer.quantity)}>Autorizar entrega</button>}
              {(own || demo) && <button className="secondary" disabled={transaction.busy} onClick={() => cancel(offer)}>Cancelar oferta</button>}
            </div>}
          </article>;
        })}
      </div> : <p>Sem ofertas das moedas configuradas neste intervalo.</p>)}
      {data && <Paging page={offerPage} older={data.hasOlderOffers} move={(page) => { setSelected(undefined); setOfferPage(page); }} />}
      {activeOffer && ttl !== undefined && feeBps !== undefined && <ProposalForm demo={demo} key={String(activeOffer.id)} offer={activeOffer}
        ttl={ttl} feeBps={feeBps}
        busy={transaction.busy} propose={propose} />}
    </Panel>
    <Panel title={demo ? '2 · Propostas e aceite' : 'Propostas e aceite'}>
      {proposals && (proposals.length ? <div className="market-cards">
        {proposals.map((proposal) => {
          const own = ownership(proposal.buyer, session.account);
          const seller = ownership(proposal.offer.seller, session.account);
          const commitment = proposal.gross + proposal.maxFee;
          return <article className="order-card" key={String(proposal.id)}>
            <h3>Proposta #{String(proposal.id)} · {orderStatus[proposal.status]}</h3>
            <p className="muted">Oferta #{String(proposal.offer.id)} · {proposal.offer.currency}</p>
            <dl className="facts">
              <div><dt>Preço por unidade</dt><dd>{brl(proposal.price)}</dd></div>
              <div><dt>Tarifa máxima</dt><dd>{brl(proposal.maxFee)}</dd></div>
              <div><dt>Validade</dt><dd>{dateTime(proposal.expiry)}</dd></div>
            </dl>
            {proposal.status === open && <div className="actions">
              {(demo || seller || own) && <button className="secondary" disabled={transaction.busy}
                onClick={() => { setReviewing(proposal); setError(undefined); }}>{own ? 'Revisar custo' : 'Revisar aceite'}</button>}
              {own && data && proposal.allowance !== undefined && proposal.allowance < commitment &&
                <button className="secondary" disabled={transaction.busy} onClick={() => approve(data.paymentToken, commitment)}>
                  Autorizar pagamento até {brl(commitment)}
                </button>}
              {(demo || own) && <button className="secondary" disabled={transaction.busy} onClick={() => cancel(proposal)}>Cancelar proposta</button>}
            </div>}
          </article>;
        })}
      </div> : <p>Ainda não há propostas neste intervalo.</p>)}
      {data && <Paging page={proposalPage} older={data.hasOlderProposals} move={(page) => { setReviewing(undefined); setProposalPage(page); }} />}
      {activeProposal && <Review demo={demo} key={String(activeProposal.id)} proposal={activeProposal} busy={transaction.busy}
        canAccept={demo || ownership(activeProposal.offer.seller, session.account)} accept={accept} />}
      {!demo && data && <p className="muted">Comprador e vendedor autorizam o mercado a mover os respectivos ativos. A permissão é compartilhada entre propostas e pode ser consumida em outra execução.</p>}
      {feedback}
    </Panel>
    <TransactionFeedback transaction={transaction} />
    {!isDemo && apiUrl && <div id="mesa-ia"><NegotiationPanel api={apiUrl} onDeal={simulateDeal} /></div>}
    <Panel title="Preços de referência">
      {!demo && <p>Preço por unidade da última negociação de cada moeda nos {referenceBlockWindow.toLocaleString('pt-BR')} blocos mais recentes.</p>}
      <dl className="facts reference-strip">{tradedCurrencies.map((currency) => {
        const quote = demo ? demoRefs[currency].reference : references.data?.[currency]?.price;
        return <div key={currency}><dt>{currency}</dt><dd>{quote !== undefined ? `${brl(quote)} por unidade` :
          references.data ? 'Sem negociação no intervalo' : 'Referência indisponível'}</dd></div>;
      })}</dl>
      {feeBps !== undefined && <p>Tarifa vigente: {units(feeBps)}% sobre o valor negociado em BRL de teste.</p>}
    </Panel>
    {ttl !== undefined && canSign && <details className="panel"><summary>Publicar uma oferta de venda</summary>
      <OfferForm demo={demo} currencies={demo ? tradedCurrencies : data!.listed} ttl={ttl} busy={transaction.busy} publish={publish} />
    </details>}
    <PricingMemory />
  </>;
}

function Paging({ page, older, move }: { page: bigint; older: boolean; move: (page: bigint) => void }) {
  return <div className="actions paging">
    <button className="secondary" disabled={page === 0n} onClick={() => move(page - 1n)}>Mais recentes</button>
    <button className="secondary" disabled={!older} onClick={() => move(page + 1n)}>Mais antigas</button>
  </div>;
}

function OfferForm({ demo, currencies, ttl, busy, publish }: {
  demo: boolean; currencies: readonly TradedCurrency[]; ttl: bigint; busy: boolean;
  publish: (currency: TradedCurrency, quantity: bigint, ask: bigint, duration: bigint) => Promise<void>;
}) {
  const [currency, setCurrency] = useState<TradedCurrency>(currencies[0] ?? 'EUR');
  const [quantity, setQuantity] = useState('');
  const [ask, setAsk] = useState('');
  const [days, setDays] = useState('7');
  const [invalid, setInvalid] = useState(false);
  const [sending, setSending] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    const amount = readUnits(quantity, 2, uint128);
    const price = readUnits(ask, 2, uint128);
    const duration = expiryDays(days, ttl);
    if (!amount || !price || !duration || !currencies.includes(currency)) { setInvalid(true); return; }
    setInvalid(false);
    setSending(true);
    try { await publish(currency, amount, price, duration); } finally { setSending(false); }
  }
  if (!currencies.length) return <p>Nenhuma moeda configurada está listada para venda.</p>;
  return <form className="form" onSubmit={(event) => void submit(event)}>
    <fieldset disabled={busy || sending}><div className="form-grid">
      <label>Moeda à venda<select value={currency} onChange={(event) => setCurrency(event.target.value as TradedCurrency)}>
        {currencies.map((name) => <option key={name}>{name}</option>)}</select></label>
      <label>Quantidade à venda<input inputMode="decimal" value={quantity} onChange={(event) => setQuantity(event.target.value)} required /></label>
      <label>Preço mínimo por unidade (BRL)<input inputMode="decimal" value={ask} onChange={(event) => setAsk(event.target.value)} required /></label>
      <label>Validade da oferta em dias<input inputMode="numeric" value={days} onChange={(event) => setDays(event.target.value)} required /></label>
    </div>
    {invalid && <p role="alert" className="notice">Informe quantidade e preço positivos e validade entre 1 e {String(ttl / day)} dias.</p>}
    <button type="submit">{demo ? 'Simular publicação' : 'Assinar oferta'}</button></fieldset>
  </form>;
}

function ProposalForm({ demo, offer, ttl, feeBps, busy, propose }: {
  demo: boolean; offer: Offer; ttl: bigint; feeBps: bigint; busy: boolean;
  propose: (offer: Offer, price: bigint, maxFee: bigint, duration: bigint) => Promise<void>;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const [price, setPrice] = useState(units(offer.ask).replaceAll('.', ''));
  const [fee, setFee] = useState(demo ? brl((offer.quantity * offer.ask + 9_999n) / 10_000n).slice(3).replaceAll('.', '') : '');
  const [days, setDays] = useState('1');
  const [error, setError] = useState<Explanation>();
  const [sending, setSending] = useState(false);
  const value = readUnits(price, 2, uint128);
  const quote = value !== undefined && value >= offer.ask ? proposalAmounts(offer.quantity, value, feeBps) : undefined;
  const overEffectiveLimit = !!quote && effectiveFeeTooHigh(quote.gross, quote.fee);
  const terms = offer.commitments;
  async function submit(event: FormEvent) {
    event.preventDefault();
    const maxFee = readUnits(fee, 2, uint128);
    const duration = expiryDays(days, ttl);
    if (value === undefined || maxFee === undefined) { setError(explainNamedError('AmountTooLarge')); return; }
    if (value < offer.ask) { setError(explainNamedError('PriceBelowAsk')); return; }
    if (!duration) { setError(explainNamedError('InvalidExpiry')); return; }
    if (overEffectiveLimit || (!demo && !terms)) return;
    setError(undefined);
    setSending(true);
    try { await propose(offer, value, maxFee, duration); } finally { setSending(false); }
  }
  return <form className="form well" onSubmit={(event) => void submit(event)}>
    <fieldset disabled={busy || sending}>
      <h3 ref={heading} tabIndex={-1}>Proposta para {units(offer.quantity)} {offer.currency} · oferta #{String(offer.id)}</h3>
      <div className="form-grid">
        <label>Preço proposto por unidade (BRL)<input value={price} inputMode="decimal" onChange={(event) => setPrice(event.target.value)} required /></label>
        <label>Tarifa máxima (BRL)<input value={fee} inputMode="decimal" onChange={(event) => setFee(event.target.value)} required /></label>
        <label>Validade da proposta em dias<input value={days} inputMode="numeric" onChange={(event) => setDays(event.target.value)} required /></label>
      </div>
      {quote && <p>Bruto {brl(quote.gross)} · Tarifa vigente {brl(quote.fee)} · Total {brl(quote.gross + quote.fee)}</p>}
      {terms && <details><summary>Tesouraria e políticas da cotação</summary>
        <p>Tesouraria <code style={{ overflowWrap: 'anywhere' }}>{terms.feeRecipient}</code></p>
        <p>{offer.currency} · versão {terms.assetPolicyVersion} · <code style={{ overflowWrap: 'anywhere' }}>{terms.assetPolicyHash}</code></p>
        <p>BRL · versão {terms.paymentPolicyVersion} · <code style={{ overflowWrap: 'anywhere' }}>{terms.paymentPolicyHash}</code></p>
      </details>}
      {overEffectiveLimit && <ExplanationCard entry={explainNamedError('EffectiveFeeTooHigh')} />}
      <small>A proposta precisa estar válida quando o vendedor aceitar. Prazo máximo: {String(ttl / day)} dias.</small>
      <button disabled={overEffectiveLimit}>{demo ? 'Simular envio da proposta' : 'Assinar proposta'}</button>
    </fieldset>
    {error && <div role="status"><ExplanationCard entry={error} /></div>}
  </form>;
}

function Review({ demo, proposal, canAccept, busy, accept }: {
  demo: boolean; proposal: Proposal; canAccept: boolean; busy: boolean; accept: (proposal: Proposal) => Promise<void>;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const [direct, setDirect] = useState('');
  const [redeem, setRedeem] = useState('');
  const fixture = demoRefs[proposal.offer.currency];
  const directValue = demo ? fixture.buy * proposal.offer.quantity / 100n : readUnits(direct, 2);
  const netRedeem = demo ? fixture.redeem * proposal.offer.quantity / 100n : readUnits(redeem, 2);
  const benefits = comparison(proposal.gross, proposal.fee, directValue, netRedeem);
  const overEffectiveLimit = effectiveFeeTooHigh(proposal.gross, proposal.fee);
  return <section className="well" aria-labelledby="proposal-review-heading">
    <h3 id="proposal-review-heading" ref={heading} tabIndex={-1}>Revisão da proposta #{String(proposal.id)}</h3>
    <dl className="facts">
      <div><dt>Valor que o vendedor recebe</dt><dd>{brl(proposal.gross)}</dd></div>
      <div><dt>Tarifa atual / máxima</dt><dd>{brl(proposal.fee)} / {brl(proposal.maxFee)}</dd></div>
      <div><dt>Total para o comprador</dt><dd><strong>{brl(benefits.total)}</strong></dd></div>
    </dl>
    {!demo && <details><summary>Comparar com compra direta e resgate</summary>
      <p>Informe suas referências em BRL para a mesma quantidade da oferta.</p>
      <div className="form-grid">
        <label>Custo da compra direta<input inputMode="decimal" value={direct} onChange={(event) => setDirect(event.target.value)} /></label>
        <label>Valor líquido de resgate<input inputMode="decimal" value={redeem} onChange={(event) => setRedeem(event.target.value)} /></label>
      </div>
    </details>}
    {demo && <p className="muted">Comparação com compra direta de {brl(directValue!)} e resgate de {brl(netRedeem!)}.</p>}
    <dl className="facts">
      <div><dt>Economia do comprador</dt><dd>{benefits.buyer === undefined ? 'Informe o custo da compra direta' : brl(benefits.buyer)}</dd></div>
      <div><dt>Ganho do vendedor sobre o resgate</dt><dd>{benefits.seller === undefined ? 'Informe o valor líquido de resgate' : brl(benefits.seller)}</dd></div>
    </dl>
    {!demo && proposal.fee > proposal.maxFee && <ExplanationCard entry={explainNamedError('FeeAboveMax')} />}
    {overEffectiveLimit && <ExplanationCard entry={explainNamedError('EffectiveFeeTooHigh')} />}
    {canAccept && <button disabled={busy || overEffectiveLimit || (!demo && proposal.fee > proposal.maxFee)}
      onClick={() => void accept(proposal)}>{demo ? 'Simular aceite' : 'Assinar aceite'}</button>}
  </section>;
}

function PricingMemory() {
  return <details className="panel pricing">
    <summary>Memória de cálculo · exemplo fictício da seção 6.1</summary>
    <p>O exemplo usa EUR e compara a negociação direta entre usuários com a compra e o resgate pela instituição.</p>
    <Table caption="Memória de cálculo do exemplo 6.1" columns={['Item', 'Cálculo', 'Valor']}>
      {pricing.linhas.map((row) => <tr key={row.chave}><th scope="row">{row.descricao}</th>
        <td>{row.formula}{row.substituicao && <><br /><small>{row.substituicao}</small></>}</td><td>{row.valor_formatado}</td></tr>)}
    </Table>
    {pricing.avisos.map((warning) => <p key={warning}>{warning}</p>)}
  </details>;
}
