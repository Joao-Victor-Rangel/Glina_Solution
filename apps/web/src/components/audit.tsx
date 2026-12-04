'use client';

import { addresses, assetAddress, assets, chain, contractNames, isDemo } from '../config';
import { demoAssets } from '../data/demo';
import { proverMutants, proverRuns } from '../data/prover';
import { read } from '../lib/chain';
import { assetAbi } from '../lib/contracts';
import { RequireConnection } from './shell';
import { useReading, useSession } from './session';
import { ExplanationCard, Explorer, PageHeader, Panel, Table } from './ui';

export default function Audit() {
  const session = useSession();
  const rpc = session.clients?.rpc;
  const view = useReading(rpc ? async () => {
    const block = await rpc.getBlockNumber();
    const versions = await Promise.all(assets.map(async (asset) => {
      const address = assetAddress(asset);
      const version = address ? await read<number>(rpc, { address, abi: assetAbi(asset), functionName: 'policyVersion' }, block) : undefined;
      return [asset, version] as const;
    }));
    return Object.fromEntries(versions);
  } : undefined, String(session.revision));
  return <>
    <PageHeader section="Evidências do projeto" title="Auditoria">Confira endereços, versões das regras e como reproduzir as verificações.</PageHeader>
    <div className="split audit-grid">
      <Panel title="Contratos">
        <p>{isDemo ? 'Ambiente local de demonstração.' : `Rede configurada: ${chain.name} (${chain.id}).`}</p>
        <Table caption="Endereços dos contratos" columns={['Contrato', 'Endereço']}>
          {contractNames.map((name) => <tr key={name}><th scope="row">{name}</th><td>{addresses[name] ?
            <Explorer kind="address" value={addresses[name]!} /> : 'Sem endereço configurado'}</td></tr>)}
        </Table>
      </Panel>
      <Panel title="Versões das políticas">
        {!isDemo && !rpc && <RequireConnection />}
        {rpc && <button className="secondary" onClick={session.refresh}>Atualizar versões</button>}
        {view.error && <ExplanationCard entry={view.error} />}
        {rpc && !view.data && !view.error && <p role="status">Consultando versões…</p>}
        {(isDemo || view.data) && <Table caption="Versões vigentes por ativo" columns={['Ativo', 'Versão vigente']}>
          {assets.map((asset) => <tr key={asset}><th scope="row">{asset}</th><td>{isDemo ? demoAssets[asset].version : view.data?.[asset] ?? '—'}</td></tr>)}
        </Table>}
      </Panel>
    </div>
    <Panel title="Verificação formal no Certora Prover">
      <p>Segunda rodada no Prover clássico, em 29/11/2026, com as especificações reforçadas e sem hipóteses otimistas. Uma regra só conta como provada quando a checagem de sanidade também passa.
        As demais terminaram com contraexemplo, timeout, sanidade sem confirmação ou execução incompleta. O registro explica cada caso.
        O mercado combina três jobs com o mesmo spec, porque o primeiro chegou ao limite de tempo.</p>
      <Table caption="Regras e invariantes provados por cena" columns={['Cena', 'Provadas', 'Commit', 'Relatório']}>
        {proverRuns.map((run) => <tr key={run.conf}><th scope="row">{run.scene} <code>{run.conf}</code></th>
          <td>{run.proven} de {run.checked}</td><td><code>{run.commit}</code></td>
          <td><a href={run.report} target="_blank" rel="noreferrer">Abrir no Certora</a></td></tr>)}
      </Table>
      <p>Mutantes: {proverMutants.killed} de {proverMutants.total} mortos pelo Prover. Os demais não rodaram porque a regra que deveria detectá-los não terminou na versão original.
        Os relatórios exigem login na Certora. <a href="/docs/reviews/round-prover-2.md">Registro completo da rodada</a></p>
    </Panel>
    <Panel title="Análise final (03/12/2026)">
      <p>Resultados reexecutados para a banca. Os casos dos experimentos são sintéticos e não há resultado com usuários reais.</p>
      <Table caption="Resultados da análise final" columns={['Item', 'Resultado', 'Leitura']}>
        <tr><th scope="row">Testes</th><td>199 de contratos, 237 de economia, 126 de API e 97 da interface</td><td>Todos passando no commit publicado.</td></tr>
        <tr><th scope="row">Contraexemplos do Prover</th><td>5 de 5 analisados</td><td>Nenhum revelou defeito no contrato. A contagem continua 94 de 161.</td></tr>
        <tr><th scope="row">Implantações na Sepolia</th><td>8 de 8 iguais aos artefatos</td><td>Mesmo fonte e configuração verificados, com imutáveis mascarados.</td></tr>
        <tr><th scope="row">Viabilidade (cenário central)</th><td>90 clientes novos por ciclo para empatar, contra 34,55 atendidos</td><td>A tarifa sozinha não paga a operação. Depende de retenção e aquisição.</td></tr>
        <tr><th scope="row">Mesa com agentes programáticos</th><td>0 de 3.508 pedidos inválidos aceitos</td><td>O árbitro do servidor segura toda saída fora das regras.</td></tr>
        <tr><th scope="row">Mesa com LLM (400 casos)</th><td>100% de acordo nos viáveis, 0 de 1.261 lances inválidos aceitos, US$ 0,94</td><td>Acordo pior que a regra (0,41 contra 0,67 do produto de Nash) e ganho puxado para o vendedor.</td></tr>
        <tr><th scope="row">Coordenação do Escritório (300 equipes)</th><td>97% do máximo teórico, 0 tetos estourados</td><td>Sem coordenação, 38% das equipes estouram; com divisão fixa, fecham 58%. Com agentes de IA em 47 equipes: 71 de 73 mesas possíveis e 0 tetos estourados.</td></tr>
      </Table>
      <p><a href="/docs/reports/analise-final.md">Relatório completo</a> · <a href="/docs/numeros-banca.md">Como citar cada número</a></p>
    </Panel>
    <div className="card-grid">
      <Panel title="Relatórios">
        <ul className="link-list">
          <li><a href="/docs/reports/gas.md">Medições de gas</a></li>
          <li><a href="/docs/review-log.md">Registro de revisões</a></li>
          <li><a href="/docs/privacidade-onchain.md">Inventário de privacidade na rede</a></li>
          <li><a href="/docs/reviews/round-prover-1.md">Rodada Prover-1 do Certora</a></li>
          <li><a href="/docs/reviews/round-prover-2.md">Rodada Prover-2 do Certora</a></li>
          <li><a href="/docs/reviews/contraexemplos-final.md">Triagem dos contraexemplos</a></li>
          <li><a href="/docs/research/analise-viabilidade-final.md">Viabilidade econômica</a></li>
          <li><a href="/docs/research/avaliacao-multiagentes.md">Avaliação dos agentes de negociação</a></li>
          <li><a href="/docs/reports/analise-final.md">Relatório da análise final</a></li>
          <li><a href="/docs/numeros-banca.md">Números conferidos</a></li>
          <li><a href="/docs/validacao-usabilidade.md">Protocolo de usabilidade</a></li>
        </ul>
        <details><summary>Comandos para reproduzir</summary>
          <pre>{`# Na raiz do repositório
npm --prefix contracts run test
npm --prefix contracts run gas
npm --prefix apps/web run typecheck
npm --prefix apps/web test
# Em apps/api, depois de criar ../../out
.venv/Scripts/python -m pytest --basetemp ../../out/pytest-auditoria`}</pre>
        </details>
      </Panel>
      <Panel title="Limitações">
        <ul className="link-list">
          <li>Os ativos, as reservas e as negociações usam valores de teste.</li>
          <li>Endereços, saldos e registros de operação podem ser consultados na blockchain pública.</li>
          <li>Uma verificação antecipada reflete o estado consultado. A rede aplica as regras vigentes quando executa a operação.</li>
          <li>A comprovação de lastro registra a declaração de um custodiante simulado.</li>
          <li>No Certora Prover, lastro na emissão, atomicidade do aceite, rollback de falha tardia e as checagens completas da atestação ainda não estão provados. A conservação de saldo está provada nas cotas; na moeda, a sanidade ainda acusa pré-condição redundante.</li>
        </ul>
      </Panel>
    </div>
  </>;
}
