import type { Metadata } from 'next';
import Office from '../../../components/office';
import { parseScenario } from '../../../lib/office';
import { originSellers } from '../../../lib/sepolia-state';
import { population, simulate, totals } from '../../../lib/twin-model';

export const metadata: Metadata = { title: 'Escritório de câmbio' };

export default async function OfficePage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const scenario = parseScenario(await searchParams);
  const sellers = scenario.origem ? originSellers(scenario.origem) : [];
  const { trades, volumeP2P } = totals(simulate(population(scenario.seed, sellers), { p2p: true, bps: scenario.bps }));
  return <Office key={JSON.stringify(scenario)} scenario={scenario} twinTrades={trades} twinVolume={volumeP2P} />;
}
