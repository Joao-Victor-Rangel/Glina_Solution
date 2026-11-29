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
      <p>Primeira rodada no Prover clássico, em 29/11/2026. Uma regra só conta como provada quando a checagem de sanidade também passa.
        As demais terminaram com contraexemplo, timeout, limite de laço ou de hash, ou prova vácua. O registro explica cada caso.</p>
      <Table caption="Regras e invariantes provados por cena" columns={['Cena', 'Provadas', 'Commit', 'Relatório']}>
        {proverRuns.map((run) => <tr key={run.conf}><th scope="row">{run.scene} <code>{run.conf}</code></th>
          <td>{run.proven} de {run.checked}</td><td><code>{run.commit}</code></td>
          <td><a href={run.report} target="_blank" rel="noreferrer">Abrir no Certora</a></td></tr>)}
      </Table>
      <p>Mutantes: {proverMutants.killed} de {proverMutants.total} mortos pelo Prover. Os outros cinco não rodaram porque a regra que deveria detectá-los não foi provada na versão original.
        Os relatórios exigem login na Certora. <a href="/docs/reviews/round-prover-1.md">Registro completo da rodada</a></p>
    </Panel>
    <div className="card-grid">
      <Panel title="Relatórios">
        <ul className="link-list">
          <li><a href="/docs/reports/gas.md">Medições de gas</a></li>
          <li><a href="/docs/review-log.md">Registro de revisões</a></li>
          <li><a href="/docs/privacidade-onchain.md">Inventário de privacidade na rede</a></li>
          <li><a href="/docs/reviews/round-prover-1.md">Rodada do Certora Prover</a></li>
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
          <li>No Certora Prover, conservação de saldo, lastro na emissão, atomicidade com rollback e assinatura do oráculo ainda não estão provados.</li>
        </ul>
      </Panel>
    </div>
  </>;
}
