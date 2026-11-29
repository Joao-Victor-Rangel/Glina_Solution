import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Shell } from '../src/components/shell';
import Home from '../src/app/page';
import Wallet from '../src/app/carteira/page';
import Market from '../src/app/mercado/page';
import Compliance from '../src/app/compliance/page';
import Reserves from '../src/app/lastro/page';
import Twin from '../src/app/digital-twin/page';
import Audit from '../src/app/auditoria/page';
import Help from '../src/app/explicacoes/page';
import twin from '../src/data/twin.json';
import pricing from '../src/data/preco-exemplo.json';
import { number } from '../src/lib/format';
import { comparison } from '../src/lib/market';

vi.mock('next/navigation', () => ({ usePathname: () => '/' }));

const pages = [
  ['Toda transferência passa pelas regras do ativo', Home],
  ['Carteira', Wallet],
  ['Mercado', Market],
  ['Compliance', Compliance],
  ['Lastro', Reserves],
  ['Digital Twin', Twin],
  ['Auditoria', Audit],
  ['Central de explicações', Help],
] as const;

describe('Páginas em demonstração sem endereços', () => {
  it.each(pages)('renderiza %s com o aviso comum', (title, Page) => {
    render(<Shell><Page /></Shell>);
    expect(screen.getByRole('heading', { level: 1, name: title })).toBeInTheDocument();
    expect(screen.getByText('Demonstração (dados fictícios)')).toBeVisible();
  });

  it('leva da página inicial e do mercado ao Escritório de câmbio', () => {
    render(<Shell><Home /></Shell>);
    expect(screen.getByRole('link', { name: 'Testar o Escritório' })).toHaveAttribute('href', '/mercado/escritorio');
    cleanup();
    render(<Shell><Market /></Shell>);
    expect(screen.getByRole('link', { name: 'Montar equipe no Escritório' })).toHaveAttribute('href', '/mercado/escritorio');
  });

  function proposal(maxFee?: string) {
    render(<Shell><Market /></Shell>);
    fireEvent.click(screen.getByRole('button', { name: 'Fazer proposta para EUR, oferta 1' }));
    if (maxFee !== undefined) fireEvent.change(screen.getByLabelText('Tarifa máxima (BRL)'), { target: { value: maxFee } });
    fireEvent.click(screen.getByRole('button', { name: 'Simular envio da proposta' }));
    fireEvent.click(screen.getByRole('button', { name: 'Revisar aceite' }));
  }

  it('permite completar a negociação fictícia e mostra custo, benefícios e recibo', () => {
    proposal();
    const review = within(screen.getByRole('region', { name: 'Revisão da proposta #1' }));
    expect(review.getByText('R$ 590,85')).toBeVisible();
    expect(review.getByText('R$ 29,15')).toBeVisible();
    expect(review.getByText('R$ 34,00')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Simular aceite' }));
    expect(screen.getByText(/Negociação concluída na simulação/)).toBeVisible();
    expect(screen.getAllByText(/· Executada/)).toHaveLength(2);
  });

  it('explica um bloqueio por tarifa máxima antes de concluir a negociação', () => {
    proposal('0');
    fireEvent.click(screen.getByRole('button', { name: 'Simular aceite' }));
    expect(screen.getByRole('heading', { name: 'Tarifa acima do limite da proposta' })).toBeVisible();
    expect(screen.getByText(/confira o custo atualizado/i)).toBeVisible();
    expect(screen.queryByText(/Negociação concluída na simulação/)).not.toBeInTheDocument();
  });
});

describe('Dados de pesquisa e comparação', () => {
  it('mostra dados do resumo CSV e alerta sobre a origem sintética e o limite de calibração', () => {
    const path = resolve(process.cwd(), '../../economics/twin/out/default/resumo.csv');
    const [header, ...lines] = readFileSync(path, 'utf8').trim().split(/\r?\n/);
    const columns = header.split(',');
    expect(twin.resumo).toEqual(lines.map((line) =>
      Object.fromEntries(line.split(',').map((field, index) => [columns[index], field]))));
    const fromCsv = lines.find((line) => line.includes(',B-A,margem_liquida_brl,'))!.split(',');
    const value = (column: string) => number(fromCsv[columns.indexOf(column)]);
    render(<Shell><Twin /></Shell>);
    expect(screen.getByText('Dados 100% sintéticos.')).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Laboratório ao vivo' })).toBeVisible();
    fireEvent.click(screen.getByText(/Experimento anterior \(v1\)/));
    expect(screen.getByText(/busca apenas a margem.*grade de tarifas para em 12%/)).toBeVisible();
    const table = screen.getByRole('table', { name: 'Médias e diferenças pareadas no cenário central' });
    const row = within(table).getByRole('row', { name: /^Margem líquida da instituição/ });
    expect(within(row).getByText(value('media_destino'))).toBeVisible();
    expect(row).toHaveTextContent(value('media'));
    expect(row).toHaveTextContent(`[${value('ic95_inf')} a ${value('ic95_sup')}]`);
    expect(screen.getByRole('heading', { name: 'Testes de estresse' })).toBeVisible();
    expect(screen.getByRole('heading', { name: 'Sensibilidade a mudanças nos parâmetros' })).toBeVisible();
  });

  it('confere o cálculo de exibição com a memória gerada pelo motor e o teste Python da SPEC 6.1', () => {
    const r = pricing.resultados;
    expect(r).toMatchObject({ B: '620.00', V: '551.00', QP: '585.00', pago_comprador: '590.85',
      u_b: '29.15', u_v: '34.00', receita_bruta_instituicao: '5.85', soma_vantagens: '69.00', margem_incremental: null });
    const cents = (value: string) => BigInt(value.replace('.', ''));
    expect(comparison(cents(r.QP!), cents(r.receita_bruta_instituicao!), cents(r.B!), cents(r.V!))).toEqual({
      total: cents(r.pago_comprador!), buyer: cents(r.u_b!), seller: cents(r.u_v!),
    });
  });
});
