import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import Office from '../src/components/office';
import { originQuery, parseOrigin } from '../src/lib/chain-origin';
import { buyerMax, gains, nash, PRICE_MAX, ruleBids, sellerMin, total, type Currency, type DeskTerms } from '../src/lib/desk';
import type { Style } from '../src/lib/negotiation';
import {
  available, canonical, committed, confirm, directLimit, fingerprint, nextLimit, parseIntent, parseScenario, release, reserve, ruleDeal,
  suggestedBudget, terms,
} from '../src/lib/office';

vi.mock('../src/config', () => ({ apiUrl: '', explorerLink: (type: string, value: string) => `https://sepolia.etherscan.io/${type}/${value}` }));

// Gerado com apps/api/glina_api/negociacao.py (rodar com Agentes sem modelo, só a regra).
const PYTHON: { moeda: Currency; unidades: number; feeBps: number; teto: number; piso: number; estilo: Style; lances: [string, string, number | null][] }[] = [
  { moeda: 'EUR', unidades: 100, feeBps: 100, teto: 62000, piso: 55100, estilo: 'equilibrado',
    lances: [['vendedor', 'propor', 619], ['comprador', 'propor', 552], ['vendedor', 'propor', 602], ['comprador', 'propor', 572], ['vendedor', 'propor', 585], ['comprador', 'aceitar', 585]] },
  { moeda: 'USD', unidades: 50, feeBps: 100, teto: 26000, piso: 23000, estilo: 'equilibrado',
    lances: [['vendedor', 'propor', 519], ['comprador', 'propor', 461], ['vendedor', 'propor', 505], ['comprador', 'propor', 478], ['vendedor', 'propor', 490], ['comprador', 'aceitar', 490]] },
  { moeda: 'USD', unidades: 50, feeBps: 100, teto: 23915, piso: 23000, estilo: 'equilibrado',
    lances: [['vendedor', 'propor', 519], ['comprador', 'propor', 461], ['vendedor', 'propor', 505], ['comprador', 'propor', 465], ['vendedor', 'propor', 490],
      ['comprador', 'propor', 469], ['vendedor', 'propor', 475], ['comprador', 'propor', 473], ['vendedor', 'aceitar', 473]] },
  { moeda: 'GBP', unidades: 30, feeBps: 50, teto: 22200, piso: 19800, estilo: 'firme',
    lances: [['vendedor', 'propor', 739], ['comprador', 'propor', 661], ['vendedor', 'propor', 720], ['comprador', 'propor', 663], ['vendedor', 'propor', 700],
      ['comprador', 'propor', 683], ['vendedor', 'aceitar', 683]] },
  { moeda: 'EUR', unidades: 100, feeBps: 200, teto: 62000, piso: 55100, estilo: 'flexivel',
    lances: [['vendedor', 'propor', 619], ['comprador', 'propor', 552], ['vendedor', 'propor', 602], ['comprador', 'propor', 583], ['vendedor', 'propor', 585], ['comprador', 'aceitar', 585]] },
  { moeda: 'USD', unidades: 50, feeBps: 100, teto: 22000, piso: 23000, estilo: 'equilibrado',
    lances: [['vendedor', 'propor', 519], ['comprador', 'propor', 435], ['vendedor', 'propor', 505], ['comprador', 'propor', 435], ['vendedor', 'propor', 490],
      ['comprador', 'propor', 435], ['vendedor', 'propor', 475], ['comprador', 'propor', 435], ['vendedor', 'desistir', null]] },
];

// Mesa.nash() da API para os mesmos casos.
const NASH = [582, 488, 467, 698, 579, null];

const scenario = { seed: 4012, bps: 100 };

describe('regra das mesas no navegador', () => {
  it.each(PYTHON)('repete os lances da API para $moeda com teto $teto ($estilo)', (c) => {
    const bids = ruleBids({ moeda: c.moeda, unidades: c.unidades, feeBps: c.feeBps, teto: c.teto, piso: c.piso,
      estiloComprador: c.estilo, estiloVendedor: 'equilibrado' });
    expect(bids.map((b) => [b.lado, b.acao, b.preco_centavos])).toEqual(c.lances);
  });

  it('acha o mesmo ponto de Nash da API', () => {
    expect(PYTHON.map((c) => nash({ moeda: c.moeda, unidades: c.unidades, feeBps: c.feeBps, teto: c.teto, piso: c.piso,
      estiloComprador: c.estilo, estiloVendedor: 'equilibrado' }))).toEqual(NASH);
  });

  const desk = (moeda: Currency, unidades: number, feeBps: number, teto: number, piso: number): DeskTerms =>
    ({ moeda, unidades, feeBps, teto, piso, estiloComprador: 'equilibrado', estiloVendedor: 'equilibrado' });

  // Mesa.preco_max_comprador e Mesa.nash() da API para os mesmos termos, incluindo o teto de preço.
  it.each([
    [desk('USD', 1, 0, 10 ** 9, 100), PRICE_MAX, PRICE_MAX],
    [desk('USD', 1, 100, 9_999_999, 1_000), 9_900_989, 4_951_000],
    [desk('EUR', 3, 100, 30_400_000, 29_970_000), PRICE_MAX, PRICE_MAX],
    [desk('EUR', 100_000, 200, 62_000_000, 55_100_000), 607, 579],
    [desk('GBP', 7, 333, 12_345_678, 1_000), 1_706_830, 853_462],
  ])('acha o mesmo limite e o mesmo Nash da API em toda a faixa (%#)', (t, max, best) => {
    expect(buyerMax(t)).toBe(max);
    expect(nash(t)).toBe(best);
  });

  it('dá o mesmo Nash da busca completa e o mesmo limite da descida centavo a centavo', () => {
    const full = (t: DeskTerms) => {
      const low = sellerMin(t);
      const high = buyerMax(t);
      const middle = Math.floor((low + high) / 2);
      let best = low;
      let key: [bigint, number] = [-1n, -Infinity];
      for (let p = low; p <= high; p += 1) {
        const [b, s] = gains(t, p);
        const next: [bigint, number] = [BigInt(b) * BigInt(s), -Math.abs(p - middle)];
        if (next[0] > key[0] || (next[0] === key[0] && next[1] > key[1])) { best = p; key = next; }
      }
      return best;
    };
    const linear = (t: DeskTerms) => {
      let p = Math.min(Math.floor(t.teto / t.unidades), PRICE_MAX);
      while (p > 0 && total(t, p) > t.teto) p -= 1;
      return p;
    };
    for (const u of [1, 2, 7, 100]) for (const fee of [0, 1, 100, 333]) {
      for (const [teto, piso] of [[u * 25_000, u * 1_000], [u * 9_001, u * 8_990], [u * 600 + 7, u * 551]]) {
        const t = desk('EUR', u, fee, teto, piso);
        expect(buyerMax(t)).toBe(linear(t));
        if (sellerMin(t) <= buyerMax(t)) expect(nash(t)).toBe(full(t));
      }
    }
    const capped = desk('USD', 1, 250, 10_300_000, 9_995_000);
    expect(nash(capped)).toBe(full(capped));
  });

  it('calcula o acordo com tarifa arredondada para cima', () => {
    const order = { moeda: 'EUR' as const, unidades: 100 };
    expect(ruleDeal(terms(order, 100, directLimit(order), 'equilibrado')).deal).toEqual({ preco: 585, bruto: 58500, tarifa: 585, total: 59085 });
  });
});

describe('orçamento compartilhado', () => {
  it('recusa a reserva que passa do teto e libera o saldo certo para renegociar', () => {
    const teto = 83000;
    let ledger = reserve([], teto, 'EUR', 1, 1, 59085);
    ledger = reserve(ledger, teto, 'USD', 1, 1, 24745);
    expect(ledger.map((r) => [r.id, r.estado])).toEqual([['R1-EUR-v1', 'ativa'], ['R2-USD-v1', 'recusada']]);
    expect(ledger[1].motivo).toBe('excede o saldo disponível de 23915 centavos em 830');
    expect(available(ledger, teto)).toBe(23915);
    expect(reserve(ledger, teto, 'EUR', 1, 1, 59085)).toBe(ledger);
    expect(nextLimit(ledger, teto, { moeda: 'USD', unidades: 50 })).toBe(23915);
    // Nunca acima da compra direta, mesmo com saldo de sobra.
    expect(nextLimit([], 100000, { moeda: 'USD', unidades: 50 })).toBe(26000);
    const done = confirm(reserve(ledger, teto, 'USD', 2, 2, 23887));
    expect(committed(done)).toBe(82972);
    expect(committed(release(ledger))).toBe(0);
  });

  it('sugere um teto que obriga a renegociar e ainda deixa fechar', () => {
    const orders = [{ moeda: 'EUR' as const, unidades: 100 }, { moeda: 'USD' as const, unidades: 50 }];
    expect(suggestedBudget(orders, 100)).toBe(83000);
    expect(ruleDeal(terms(orders[1], 100, 83000 - 59085, 'equilibrado')).deal?.total).toBe(23887);
  });

  it('lê o pedido em texto e o cenário da URL', () => {
    expect(parseIntent('Quero 100 euros, 50 dólares e 20 libras; até R$ 1.234,50 com tarifas')).toEqual({
      orders: [{ moeda: 'EUR', unidades: 100 }, { moeda: 'USD', unidades: 50 }, { moeda: 'GBP', unidades: 20 }], teto: 123450 });
    expect(parseIntent('nada aqui')).toEqual({ orders: [], teto: undefined });
    expect(parseScenario({ semente: '77', bps: '200' })).toEqual({ seed: 77, bps: 200 });
    expect(parseScenario({ semente: 'x', bps: '137' })).toEqual({ seed: 4012, bps: 100 });
  });

  it('lê a origem na Sepolia do link e descarta a origem fora do formato', () => {
    const link = { semente: '4012', bps: '100', fonte: 'ao_vivo', bloco: '12236874', tarifa_rede: '100', ofertas: '2:100:570,5:30.5:600' };
    const origem = { fonte: 'ao_vivo', bloco: 12236874, tarifaBps: 100, ofertas: [{ id: '2', unidades: 100, preco: 570 }, { id: '5', unidades: 30.5, preco: 600 }] };
    expect(parseScenario(link)).toEqual({ seed: 4012, bps: 100, origem });
    expect(originQuery(parseOrigin(link)!)).toEqual({ fonte: 'ao_vivo', bloco: '12236874', tarifa_rede: '100', ofertas: '2:100:570,5:30.5:600' });
    expect(parseOrigin({ ...link, ofertas: '' })).toMatchObject({ ofertas: [] });
    for (const bad of [{ fonte: 'outra' }, { bloco: '0' }, { bloco: '12a' }, { tarifa_rede: '20000' }, { ofertas: '2:100:570,2:10:570' },
      { ofertas: '2:0:570' }, { ofertas: 'x' }, { ofertas: Array.from({ length: 9 }, (_, i) => `${i}:10:570`).join(',') }]) {
      expect(parseScenario({ ...link, ...bad })).toEqual({ seed: 4012, bps: 100 });
    }
  });

  it('a ficha canônica não depende da ordem das chaves', () => {
    expect(canonical({ b: 1, a: [{ d: 2, c: undefined }] })).toBe(canonical({ a: [{ d: 2 }], b: 1 }));
  });
});

describe('Escritório de câmbio', () => {
  async function negotiateDefault(from: Parameters<typeof Office>[0]['scenario'] = scenario) {
    render(<Office scenario={from} twinTrades={12} twinVolume={3400} pace={0} />);
    expect(screen.getByRole('heading', { level: 1, name: 'Escritório de câmbio' })).toBeVisible();
    expect(screen.getByLabelText('Teto total com tarifas (R$)')).toHaveValue('830,00');
    fireEvent.click(screen.getByRole('button', { name: 'Montar equipe e negociar' }));
    await screen.findByRole('button', { name: 'Renegociar USD' });
    const budget = within(screen.getByRole('region', { name: 'Orçamento da equipe' }));
    expect(budget.getByText(/excede o teto em R\$ 8,30/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Renegociar USD' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Revisar plano' }));
    const review = within(screen.getByRole('region', { name: 'Revisão do plano v2' }));
    expect(review.getByText(/Total de R\$ 829,72 para um teto de R\$ 830,00/)).toBeVisible();
    expect(review.getByText('R$ 4,73')).toBeVisible();
  }

  it('negocia em paralelo, recusa o excesso, renegocia e liquida com ficha e mandatos encadeados', async () => {
    await negotiateDefault();
    const coordinator = within(screen.getByRole('group', { name: 'Coordenador da equipe' }));
    expect(coordinator.getByText('v2')).toBeVisible();
    const timeline = within(screen.getByRole('region', { name: 'Linha do tempo do coordenador' }));
    expect(timeline.getByText('Recusa')).toBeVisible();
    expect(timeline.getByText('Renegociação')).toBeVisible();
    expect(timeline.getByText(/Mandato de intenção registrado/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Aprovar e simular aceite' }));
    expect(screen.getByRole('heading', { name: 'Plano liquidado na simulação' })).toBeVisible();
    // Ficha, mandato de intenção e mandato do carrinho: três impressões digitais completas.
    await waitFor(() => expect(screen.getAllByText(/^[0-9a-f]{64}$/)).toHaveLength(3));
    expect(screen.getByRole('link', { name: 'Baixar ficha (JSON)' })).toHaveAttribute('download', expect.stringMatching(/^ficha-escritorio-[0-9a-f]{8}\.json$/));
    expect(screen.queryByText(/55100|23000/)).not.toBeInTheDocument();
    const ficha = JSON.parse(screen.getByText(/glina-nexus\/ficha-escritorio@1/).textContent!);
    const { intencao, carrinho } = ficha.mandatos;
    expect(await fingerprint(intencao.documento)).toBe(intencao.sha256);
    expect(await fingerprint(carrinho.documento)).toBe(carrinho.sha256);
    expect(carrinho.documento).toMatchObject({ mandato_intencao_sha256: intencao.sha256, versao_plano: 2, total_centavos: 82972, dentro_do_teto: true });
    expect(intencao.documento.politicas.equipe.assinatura).toBe('nunca pela IA');
    expect(intencao.documento.cenario.origem_rede).toBeNull();
    expect(screen.getByText(/Só sintético/)).toBeVisible();
  });

  it('leva o bloco e as ofertas da Sepolia até o mandato de intenção e a ficha', async () => {
    const origem = { fonte: 'ao_vivo' as const, bloco: 12236874, tarifaBps: 100, ofertas: [{ id: '2', unidades: 100, preco: 570 }] };
    await negotiateDefault({ ...scenario, origem });
    fireEvent.click(screen.getByRole('button', { name: 'Aprovar e simular aceite' }));
    await waitFor(() => expect(screen.getAllByText(/^[0-9a-f]{64}$/)).toHaveLength(3));
    expect(screen.getByText(/Sepolia, bloco 12\.236\.874 \(lido ao vivo\), tarifa do contrato 1%, ofertas #2/)).toBeVisible();
    const ficha = JSON.parse(screen.getByText(/glina-nexus\/ficha-escritorio@1/).textContent!);
    const { intencao } = ficha.mandatos;
    expect(await fingerprint(intencao.documento)).toBe(intencao.sha256);
    const expected = {
      rede: 'sepolia', chain_id: 11155111, contrato_mercado: '0xb41B316D3f1295071AB24a540174B473B7194994', bloco: 12236874,
      fonte: 'lido ao vivo pelo RPC público', tarifa_contrato_bps: 100, ofertas_eur: [{ id: '2', unidades: 100, preco_centavos: 570 }],
    };
    expect(intencao.documento.cenario.origem_rede).toMatchObject(expected);
    expect(intencao.documento.cenario.origem_rede.como_verificar).toMatch(/no bloco 12236874: feeBps\(\) deve dar 100/);
    expect(ficha.cenario.origem_rede).toEqual(intencao.documento.cenario.origem_rede);
  });

  it('mostra a origem na Sepolia no cenário do pedido', () => {
    const origem = { fonte: 'registro' as const, bloco: 12233589, tarifaBps: 100, ofertas: [{ id: '2', unidades: 100, preco: 570 }] };
    render(<Office scenario={{ ...scenario, origem }} twinTrades={12} twinVolume={3400} pace={0} />);
    expect(screen.getByRole('link', { name: 'Bloco 12.233.589' })).toHaveAttribute('href', 'https://sepolia.etherscan.io/block/12233589');
    expect(screen.getByText('#2: 100 EUR a R$ 5,70')).toBeVisible();
    expect(screen.getByText(/registro do deploy/)).toBeVisible();
  });

  it('monta uma equipe pronta e mostra as políticas de cada mesa', () => {
    render(<Office scenario={scenario} twinTrades={12} twinVolume={3400} pace={0} />);
    fireEvent.click(screen.getByRole('button', { name: /Viagem à Europa/ }));
    expect(screen.getByRole('button', { name: /Viagem à Europa/ })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('status')).toHaveTextContent(/Equipe “Viagem à Europa” montada: 2 mesas/);
    const policies = within(screen.getByRole('table', { name: 'Políticas ativas' }));
    expect(policies.getByRole('rowheader', { name: 'Mesa EUR R$ 1.240,00' })).toBeVisible();
    expect(policies.getByRole('rowheader', { name: 'Mesa GBP R$ 740,00' })).toBeVisible();
    expect(policies.getAllByText(/piso do vendedor privado/)).toHaveLength(2);
  });

  it('compara a regra com o ponto de Nash quando a API não está configurada', async () => {
    await negotiateDefault();
    fireEvent.click(screen.getByRole('button', { name: 'Ver a regra contra o Nash' }));
    const table = within(await screen.findByRole('table', { name: 'Regra e IA nas mesmas mesas' }));
    expect(table.getAllByRole('row')).toHaveLength(3);
    expect(screen.getByText(/Nash da mesa EUR: R\$ 5,82 · Nash da mesa USD: R\$ 4,67/)).toBeVisible();
    expect(table.getByText('+R$ 0,03')).toBeVisible();
  });

  it('bloqueia o aceite com credencial revogada e não movimenta nada', async () => {
    await negotiateDefault();
    fireEvent.click(screen.getByLabelText(/credencial do comprador revogada/));
    fireEvent.click(screen.getByRole('button', { name: 'Aprovar e simular aceite' }));
    expect(screen.getByRole('heading', { name: 'Aceite bloqueado' })).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Recebimento indisponível' })).toBeVisible();
    const moved = within(screen.getByRole('table', { name: 'Movimentações por mesa' }));
    expect(moved.getAllByText('Revertida: nada movimentado')).toHaveLength(2);
    expect(moved.getAllByText('R$ 0,00')).toHaveLength(4);
    expect(within(screen.getByRole('region', { name: 'Orçamento da equipe' })).getByText('Reservado').nextSibling).toHaveTextContent('R$ 0,00');
    fireEvent.click(screen.getByRole('button', { name: 'Revisar de novo com credencial válida' }));
    expect(screen.getByRole('heading', { name: 'Revisão do plano v3' })).toBeVisible();
  });
});
