import { fireEvent, render, screen } from '@testing-library/react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import Twin from '../src/components/twin';
import { realSellers, recordedState } from '../src/lib/sepolia-state';
import { annuity, breakEven, recommend, twin, withValue } from '../src/lib/twin-data';
import { population, simulate, totals } from '../src/lib/twin-model';

// Sem rede nos testes: a leitura ao vivo falha e o gêmeo usa o registro do deploy.
vi.mock('../src/lib/sepolia-state', async (original) => ({
  ...await original<typeof import('../src/lib/sepolia-state')>(),
  readLiveState: () => Promise.reject(new Error('sem rede')),
}));

const out = resolve(process.cwd(), '../../economics/twin/out/v2');
function csv(name: string) {
  const [head, ...lines] = readFileSync(resolve(out, name), 'utf8').trim().split(/\r?\n/);
  const keys = head.split(',');
  return lines.map((line) => Object.fromEntries(line.split(',').map((value, i) => [keys[i], value])));
}

describe('dados do Digital Twin v2', () => {
  it('seguem as saídas do experimento em Python', () => {
    const summary = JSON.parse(readFileSync(resolve(out, 'web-summary.json'), 'utf8'));
    expect(twin.grade.map((p) => [p.bps, p.margem, p.utilidade, p.volume_p2p]))
      .toEqual(summary.grade.map((g: Record<string, number>) => [g.tarifa_bps, g.margem_liquida_brl, g.utilidade_usuarios_brl, g.volume_p2p_eur]));
    const be = csv('breakeven.csv').filter((r) => r.alfa === '1.0');
    for (const point of twin.grade) {
      const row = be.find((r) => Number(r.tarifa_bps) === point.bps)!;
      expect(point.atendidos).toBeCloseTo(Number(row.n_atendido_media), 2);
      expect(point.margem_ic[0]).toBeCloseTo(Number(row.dif_margem_ic95_inf), 2);
    }
  });

  it('a calculadora reproduz o valor futuro do cenário V2 do experimento', () => {
    const pareto = csv('pareto.csv').filter((r) => r.cenario_valor === 'V2_moderado' && r.definicao_volume === 'eur' && r.tarifa_bps);
    for (const bps of [0, 100, 200]) {
      const row = pareto.find((r) => Number(r.tarifa_bps) === bps)!;
      const point = twin.grade.find((p) => p.bps === bps)!;
      expect(withValue(point, 15, 0.7)).toBeCloseTo(Number(row.dif_pi_mais_v_vs_A_ava), 0);
    }
    const cap = twin.grade.at(-1)!;
    expect(withValue(cap, breakEven(cap, 0.7), 0.7)).toBeCloseTo(0, 6);
    expect(annuity(0.3, 0, 12)).toBeCloseTo(0.4285712, 6);
  });
});

describe('réplica do modelo no navegador', () => {
  it('mantém os mesmos clientes para as duas regras e mostra o efeito esperado', () => {
    expect(population(7)).toEqual(population(7));
    const people = population(4012);
    const a = totals(simulate(people, { p2p: false, bps: 0 }));
    const free = totals(simulate(people, { p2p: true, bps: 0 }));
    const capped = totals(simulate(people, { p2p: true, bps: 200 }));
    expect(a.volumeP2P).toBe(0);
    expect(a.newServed).toBe(0);
    expect(free.volumeP2P).toBeGreaterThan(0);
    expect(free.newServed).toBeGreaterThan(0);
    expect(free.margin).toBeLessThan(a.margin);
    expect(free.benefit).toBeGreaterThan(a.benefit);
    expect(capped.margin).toBeGreaterThan(free.margin);
    const all = simulate(people, { p2p: true, bps: 100 });
    expect(all).toHaveLength(people.people.length);
    for (const agent of all) if (agent.outcome === 'p2p') expect(all[agent.partner!].partner).toBe(agent.id);
  });
});

describe('recomendação de tarifa e estado da Sepolia', () => {
  it('otimiza o objetivo dentro da restrição e mostra o empate estatístico da margem', () => {
    const pick = recommend('margem', 0.9);
    expect(pick.point.bps).toBe(110);
    expect(pick.binding).toBe(true);
    expect(pick.unconstrained.bps).toBe(200);
    expect(pick.ties).toEqual([50, 110]);
    expect(recommend('margem', 0).point.bps).toBe(200);
    expect(recommend('utilidade', 0).point.bps).toBe(0);
    expect(recommend('volume', 0.5).ties).toBeNull();
  });

  it('coloca a oferta aberta da Sepolia no livro sem mudar os clientes sorteados', () => {
    expect(realSellers(recordedState)).toEqual([{ lot: 100, reserve: 570, label: '#2' }]);
    const base = population(4012);
    const withChain = population(4012, realSellers(recordedState));
    expect(withChain.people.slice(0, base.people.length)).toEqual(base.people);
    const seller = withChain.people.at(-1)!;
    expect(seller).toMatchObject({ side: 'venda', real: '#2', lot: 100, reserve: 570, arrive: 0 });
    const market = simulate(withChain, { p2p: true, bps: 100 });
    expect(market.find((a) => a.real === '#2')).toBeDefined();
    // Sem negociação entre usuários, o resgate direto paga menos que o preço pedido: a oferta não sai.
    expect(simulate(withChain, { p2p: false, bps: 0 }).find((a) => a.real === '#2')!.outcome).toBe('saida');
  });
});

describe('página do Digital Twin', () => {
  it('recomenda uma tarifa e aplica no laboratório', () => {
    render(<Twin />);
    expect(screen.getByText('1,1%', { selector: '.advisor-pick strong' })).toBeVisible();
    expect(screen.getByText(/entre 50 e 110 bps não se distingue/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Aplicar no laboratório' }));
    expect(screen.getByText('1,1%', { selector: '.tariff-control strong' })).toBeVisible();
    expect(screen.getByRole('button', { name: 'Já aplicada no laboratório' })).toBeDisabled();
    fireEvent.click(screen.getByRole('button', { name: 'Ganho dos clientes' }));
    expect(screen.getByText('0%', { selector: '.advisor-pick strong' })).toBeVisible();
  });

  it('começa do estado da Sepolia e cai no registro do deploy sem rede', async () => {
    render(<Twin />);
    fireEvent.click(screen.getByRole('checkbox', { name: 'Começar do estado da Sepolia' }));
    expect(await screen.findByText('Registro do deploy')).toBeVisible();
    expect(screen.getByText(/O RPC público da Sepolia não respondeu/)).toBeVisible();
    expect(screen.getByText(/Oferta #2: 100 EUR a R\$ 5,70 por unidade/)).toBeVisible();
    expect(screen.getByText('1%', { selector: '.tariff-control strong' })).toBeVisible();
    const link = new URL(screen.getByRole('link', { name: 'Montar equipe com esta rodada' }).getAttribute('href')!, 'https://x.test');
    expect(Object.fromEntries(link.searchParams)).toEqual({
      semente: '4012', bps: '100', fonte: 'registro', bloco: '12233589', tarifa_rede: '100', ofertas: '2:100:570' });
    expect(screen.getByText(/com o bloco 12\.233\.589 da Sepolia e as ofertas reais/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Ir para o fim' }));
    expect(screen.getByText(/Lote de 100 € (casou com um comprador no período \d+|foi ao canal direto|saiu sem negócio)/)).toBeVisible();
  });

  it('liga a tarifa, a rodada ao vivo e a calculadora', () => {
    render(<Twin />);
    expect(screen.getByText('1%', { selector: '.tariff-control strong' })).toBeVisible();
    fireEvent.change(screen.getByRole('slider', { name: /Tarifa da Glina/ }), { target: { value: String(twin.grade.length - 1) } });
    expect(screen.getByText('2%', { selector: '.tariff-control strong' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Ir para o fim' }));
    expect(screen.getByText('Rodada concluída')).toBeVisible();
    expect(screen.getByRole('button', { name: 'Rodar de novo' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: /R\$ 15 por ciclo/ }));
    expect(screen.getByText(/Fica abaixo de A/)).toBeVisible();
    fireEvent.change(screen.getByRole('slider', { name: /Receita por ciclo/ }), { target: { value: '80' } });
    expect(screen.getByText(/Supera A/)).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'A · só canal direto' }));
    expect(screen.getByRole('slider', { name: /Tarifa da Glina/ })).toBeDisabled();
  });
});
