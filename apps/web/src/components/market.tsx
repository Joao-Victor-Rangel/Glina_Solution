'use client';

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
import NegotiationPanel from './negotiation';
import { RequireConnection } from './shell';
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

export default function Market() {
  const session = useSession();
  const transaction = useTransaction();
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
  const rpc = session.clients?.rpc;
  const view = useReading(rpc && addresses.SecondaryMarket
    ? () => marketData(rpc, session.account, offerPage, proposalPage) : undefined,
    `${session.revision}:${offerPage}:${proposalPage}`);
  const references = useReading(rpc && addresses.SecondaryMarket ? () => marketReferences(rpc) : undefined, String(session.revision));
  const data = view.data;
  const offers = isDemo ? demoOffers : data?.offers;
  const proposals = isDemo ? demoProposals : data?.proposals;
  const ttl = isDemo ? demoDuration : data?.maxTtl;
  const canSign = isDemo || session.connected;
  const feeBps = isDemo ? demoFeeBps : data?.feeBps;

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
    if (isDemo) {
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
    if (isDemo) {
      const { gross, fee } = proposalAmounts(offer.quantity, price, demoFeeBps);
      setDemoProposals((rows) => [{ id: BigInt(rows.length + 1), offer, price, maxFee,
        expiry: demoDate + duration, status: open, gross, fee }, ...rows]);
      setDemoResult('Proposta registrada. Agora abra “Revisar aceite” para simular a decisão de quem vende.');
      setSelected(undefined);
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
    if (!isDemo) {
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
    if (isDemo) {
      if (proposal.fee > proposal.maxFee) {
        setError(explainNamedError('FeeAboveMax'));
        return;
      }
      setDemoOffers((rows) => rows.map((offer) => offer.id === proposal.offer.id ? { ...offer, status: executed } : offer));
      setDemoProposals((rows) => rows.map((row) => row.id === proposal.id ? { ...row, status: executed } :
        row.offer.id === proposal.offer.id && row.status === open ? { ...row, status: 5 } : row));
      setDemoResult(`Negociação simulada concluída. O comprador pagou ${brl(proposal.gross + proposal.fee)} e o vendedor recebeu ${brl(proposal.gross)}.`);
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
    offer.status === open && (isDemo || offer.commitments)) ? selected : undefined;
  const activeProposal = proposals?.find((proposal) =>
    reviewing && reviewing.id === proposal.id && reviewing.hash === proposal.hash && proposal.status === open);
  return <>
    <PageHeader section="Câmbio entre usuários" title="Mercado">Veja ofertas de EUR, USD e GBP de teste e confira o custo total antes de negociar.</PageHeader>
    {isDemo && <p className="notice"><strong>Experimente uma negociação.</strong> Escolha uma oferta, envie sua proposta e revise o aceite como vendedor. Para testar uma rejeição, proponha tarifa máxima de R$ 0,00.</p>}
    {!isDemo && !addresses.SecondaryMarket && <p className="notice">Configure o endereço do mercado para consultar ofertas.</p>}
    {!isDemo && !rpc && <RequireConnection />}
    {!isDemo && rpc && !session.connected && <RequireConnection account />}
    {rpc && addresses.SecondaryMarket && <div className="actions page-actions"><button className="secondary" onClick={refresh} disabled={transaction.busy}>Atualizar mercado</button></div>}
    {view.error && <ExplanationCard entry={view.error} />}
    {rpc && addresses.SecondaryMarket && !data && !view.error && <p role="status">Consultando ofertas e propostas…</p>}
    <Panel title="Preços de referência">
      {!isDemo && <p>Preço por unidade da última negociação de cada moeda nos {referenceBlockWindow.toLocaleString('pt-BR')} blocos mais recentes.</p>}
      <dl className="facts reference-strip">{tradedCurrencies.map((currency) => {
        const quote = isDemo ? demoRefs[currency].reference : references.data?.[currency]?.price;
        return <div key={currency}><dt>{currency}</dt><dd>{quote !== undefined ? `${brl(quote)} por unidade` :
          references.data ? 'Sem negociação no intervalo' : 'Referência indisponível'}</dd></div>;
      })}</dl>
      {feeBps !== undefined && <p>Tarifa vigente: {units(feeBps)}% sobre o valor negociado em BRL de teste.</p>}
    </Panel>
    {!isDemo && apiUrl && <NegotiationPanel api={apiUrl} />}
    {ttl !== undefined && canSign && <details className="panel"><summary>Publicar oferta de venda</summary>
      <OfferForm currencies={isDemo ? tradedCurrencies : data!.listed} ttl={ttl} busy={transaction.busy} publish={publish} />
    </details>}
    <Panel title="Ofertas e histórico">
      {offers && (offers.length ? <div className="market-cards">
        {offers.map((offer) => {
          const own = ownership(offer.seller, session.account);
          return <article className="order-card" key={String(offer.id)}>
            <h3>{units(offer.quantity)} {offer.currency}</h3>
            <p className="muted">Oferta #{String(offer.id)} · {orderStatus[offer.status]}</p>
            <dl className="facts"><div><dt>Preço mínimo por unidade</dt><dd>{brl(offer.ask)}</dd></div>
              <div><dt>Validade</dt><dd>{dateTime(offer.expiry)}</dd></div></dl>
            {offer.status === open && <div className="actions">
              {!own && <button className="secondary" disabled={!canSign || transaction.busy || (!isDemo && !offer.commitments)}
                aria-label={`Fazer proposta para ${offer.currency}, oferta ${offer.id}`}
                onClick={() => { setSelected(offer); setError(undefined); }}>Fazer proposta</button>}
              {own && offer.token && offer.allowance !== undefined && offer.allowance < offer.quantity &&
                <button className="secondary" disabled={transaction.busy} onClick={() => approve(offer.token!, offer.quantity)}>Autorizar entrega</button>}
              {(own || isDemo) && <button className="secondary" disabled={transaction.busy} onClick={() => cancel(offer)}>Cancelar oferta</button>}
            </div>}
          </article>;
        })}
      </div> : <p>Sem ofertas das moedas configuradas neste intervalo.</p>)}
      {data && <Paging page={offerPage} older={data.hasOlderOffers} move={(page) => { setSelected(undefined); setOfferPage(page); }} />}
      {activeOffer && ttl !== undefined && feeBps !== undefined && <ProposalForm key={String(activeOffer.id)} offer={activeOffer}
        ttl={ttl} feeBps={feeBps}
        busy={transaction.busy} propose={propose} />}
    </Panel>
    <Panel title="Propostas e aceite">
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
              {(isDemo || seller || own) && <button className="secondary" disabled={transaction.busy}
                onClick={() => { setReviewing(proposal); setError(undefined); }}>{own ? 'Revisar custo' : 'Revisar aceite'}</button>}
              {own && data && proposal.allowance !== undefined && proposal.allowance < commitment &&
                <button className="secondary" disabled={transaction.busy} onClick={() => approve(data.paymentToken, commitment)}>
                  Autorizar pagamento até {brl(commitment)}
                </button>}
              {(isDemo || own) && <button className="secondary" disabled={transaction.busy} onClick={() => cancel(proposal)}>Cancelar proposta</button>}
            </div>}
          </article>;
        })}
      </div> : <p>Ainda não há propostas neste intervalo.</p>)}
      {data && <Paging page={proposalPage} older={data.hasOlderProposals} move={(page) => { setReviewing(undefined); setProposalPage(page); }} />}
      {activeProposal && <Review key={String(activeProposal.id)} proposal={activeProposal} busy={transaction.busy}
        canAccept={isDemo || ownership(activeProposal.offer.seller, session.account)} accept={accept} />}
      {!isDemo && data && <p className="muted">Comprador e vendedor autorizam o mercado a mover os respectivos ativos. A permissão é compartilhada entre propostas e pode ser consumida em outra execução.</p>}
    </Panel>
    <div aria-live="polite">
      {demoResult && <p className="notice positive">{demoResult}</p>}
      {error && <ExplanationCard entry={error} technical />}
    </div>
    <TransactionFeedback transaction={transaction} />
    <PricingMemory />
  </>;
}

function Paging({ page, older, move }: { page: bigint; older: boolean; move: (page: bigint) => void }) {
  return <div className="actions paging">
    <button className="secondary" disabled={page === 0n} onClick={() => move(page - 1n)}>Mais recentes</button>
    <button className="secondary" disabled={!older} onClick={() => move(page + 1n)}>Mais antigas</button>
  </div>;
}

function OfferForm({ currencies, ttl, busy, publish }: {
  currencies: readonly TradedCurrency[]; ttl: bigint; busy: boolean;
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
    <button type="submit">{isDemo ? 'Simular publicação' : 'Assinar oferta'}</button></fieldset>
  </form>;
}

function ProposalForm({ offer, ttl, feeBps, busy, propose }: {
  offer: Offer; ttl: bigint; feeBps: bigint; busy: boolean;
  propose: (offer: Offer, price: bigint, maxFee: bigint, duration: bigint) => Promise<void>;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const [price, setPrice] = useState(units(offer.ask).replaceAll('.', ''));
  const [fee, setFee] = useState(isDemo ? brl((offer.quantity * offer.ask + 9_999n) / 10_000n).slice(3).replaceAll('.', '') : '');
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
    if (overEffectiveLimit || (!isDemo && !terms)) return;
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
      <button disabled={overEffectiveLimit}>{isDemo ? 'Simular envio da proposta' : 'Assinar proposta'}</button>
    </fieldset>
    {error && <div role="status"><ExplanationCard entry={error} /></div>}
  </form>;
}

function Review({ proposal, canAccept, busy, accept }: {
  proposal: Proposal; canAccept: boolean; busy: boolean; accept: (proposal: Proposal) => Promise<void>;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const [direct, setDirect] = useState('');
  const [redeem, setRedeem] = useState('');
  const fixture = demoRefs[proposal.offer.currency];
  const directValue = isDemo ? fixture.buy * proposal.offer.quantity / 100n : readUnits(direct, 2);
  const netRedeem = isDemo ? fixture.redeem * proposal.offer.quantity / 100n : readUnits(redeem, 2);
  const benefits = comparison(proposal.gross, proposal.fee, directValue, netRedeem);
  const overEffectiveLimit = effectiveFeeTooHigh(proposal.gross, proposal.fee);
  return <section className="well" aria-labelledby="proposal-review-heading">
    <h3 id="proposal-review-heading" ref={heading} tabIndex={-1}>Revisão da proposta #{String(proposal.id)}</h3>
    <dl className="facts">
      <div><dt>Valor que o vendedor recebe</dt><dd>{brl(proposal.gross)}</dd></div>
      <div><dt>Tarifa atual / máxima</dt><dd>{brl(proposal.fee)} / {brl(proposal.maxFee)}</dd></div>
      <div><dt>Total para o comprador</dt><dd><strong>{brl(benefits.total)}</strong></dd></div>
    </dl>
    {!isDemo && <details><summary>Comparar com compra direta e resgate</summary>
      <p>Informe suas referências em BRL para a mesma quantidade da oferta.</p>
      <div className="form-grid">
        <label>Custo da compra direta<input inputMode="decimal" value={direct} onChange={(event) => setDirect(event.target.value)} /></label>
        <label>Valor líquido de resgate<input inputMode="decimal" value={redeem} onChange={(event) => setRedeem(event.target.value)} /></label>
      </div>
    </details>}
    {isDemo && <p className="muted">Comparação com compra direta de {brl(directValue!)} e resgate de {brl(netRedeem!)}.</p>}
    <dl className="facts">
      <div><dt>Economia do comprador</dt><dd>{benefits.buyer === undefined ? 'Informe o custo da compra direta' : brl(benefits.buyer)}</dd></div>
      <div><dt>Ganho do vendedor sobre o resgate</dt><dd>{benefits.seller === undefined ? 'Informe o valor líquido de resgate' : brl(benefits.seller)}</dd></div>
    </dl>
    {!isDemo && proposal.fee > proposal.maxFee && <ExplanationCard entry={explainNamedError('FeeAboveMax')} />}
    {overEffectiveLimit && <ExplanationCard entry={explainNamedError('EffectiveFeeTooHigh')} />}
    {canAccept && <button disabled={busy || overEffectiveLimit || (!isDemo && proposal.fee > proposal.maxFee)}
      onClick={() => void accept(proposal)}>{isDemo ? 'Simular aceite' : 'Assinar aceite'}</button>}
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
