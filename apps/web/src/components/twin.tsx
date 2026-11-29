'use client';

import { useState } from 'react';
import { annuity, breakEven, money, signedMoney, tariff, twin } from '../lib/twin-data';
import { Sensitivity, TariffDilemma, ValueCalculator } from './twin-charts';
import { FeeAdvisor } from './twin-advisor';
import { TwinLab } from './twin-lab';
import { TwinV1 } from './twin-v1';
import { PageHeader } from './ui';

const cap = twin.grade[twin.grade.length - 1];

export default function Twin() {
  const [index, setIndex] = useState(twin.grade.findIndex((p) => p.bps === 100));
  return <>
    <PageHeader section="Simulação econômica" title="Digital Twin">Um mercado de câmbio inteiro em miniatura. Clientes chegam, esperam,
      negociam entre si ou recorrem ao canal da Glina. Mude a regra e veja, ao vivo, quem ganha e quem perde.</PageHeader>

    <dl className="twin-headline" aria-label="Resultado do experimento com tarifa no teto do contrato">
      <div><dt>Clientes ganham</dt><dd>{signedMoney(cap.utilidade)}</dd><p>por trajetória, com a negociação entre usuários e tarifa no teto de {tariff(cap.bps)}</p></div>
      <div><dt>A Glina deixa de ganhar</dt><dd>{money(-cap.margem)}</dd><p>de margem na mesma comparação, porque parte dos clientes sai do canal direto</p></div>
      <div><dt>Ponto de empate</dt><dd>{money(breakEven(cap, 0.7), 2)}</dd><p>por ciclo que cada novo cliente precisa render, com 70% de retenção, para compensar</p></div>
    </dl>
    <p className="notice warning"><strong>Dados 100% sintéticos.</strong> Clientes, cotações e valor futuro são hipotéticos. Os números mostram
      o mecanismo e dependem das hipóteses, não são previsão para a Glina. Médias de {twin.n_avaliacao} trajetórias pareadas.</p>

    <TwinLab index={index} onIndex={setIndex} />

    <FeeAdvisor index={index} onIndex={setIndex} />

    <section className="panel" aria-labelledby="dilema">
      <h2 id="dilema">O dilema da tarifa</h2>
      <TariffDilemma index={index} />
    </section>

    <section className="panel" aria-labelledby="valor">
      <h2 id="valor">Quanto vale um novo cliente?</h2>
      <ValueCalculator index={index} />
    </section>

    <section className="panel" aria-labelledby="sensibilidade">
      <h2 id="sensibilidade">O que mais mexe no resultado</h2>
      <Sensitivity />
    </section>

    <section className="panel" aria-labelledby="como">
      <h2 id="como">Como o gêmeo funciona</h2>
      <ol className="twin-steps">
        <li><strong>Gera clientes.</strong> A cada período chegam compradores, vendedores e potenciais novos clientes, com lote, prazo, paciência e preço máximo ou mínimo sorteados.</li>
        <li><strong>Aplica a regra.</strong> Em A, todo pedido vai para o canal direto. Com negociação entre usuários, os pedidos esperam no livro e casam por lote quando o comprador paga mais do que o vendedor aceita, já com a tarifa do contrato.</li>
        <li><strong>Compara em pares.</strong> As mesmas {twin.n_avaliacao} trajetórias rodam em cada regra. A diferença entre elas mede só o efeito da regra, com intervalo de confiança de 95% por bootstrap.</li>
      </ol>
      <p className="muted small">Valor de um cliente mantido por {twin.anuidade.horizonte} ciclos com desconto de {twin.anuidade.desconto * 100}% por ciclo:
        R$ 1 por ciclo vale {money(annuity(0.7), 2)} hoje com 70% de retenção. Para reproduzir o experimento: <code>{twin.comando}</code></p>
    </section>

    <details className="panel">
      <summary>Experimento anterior (v1): A, B e C com tarifa calibrada até 12% (contrafactual histórico)</summary>
      <p className="notice">Contrafactual histórico: a grade da v1 vai até 12%, mas o contrato aceita tarifa efetiva de no máximo {tariff(twin.teto_contrato_bps)}.</p>
      <TwinV1 />
    </details>
  </>;
}
