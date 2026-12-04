import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

// Caminhos relativos a docs/; os que começam com research/ vêm da pasta research/ da raiz.
const paths = ['reports/gas.md', 'review-log.md', 'privacidade-onchain.md', 'reviews/round-prover-1.md', 'reviews/round-prover-2.md',
  'reviews/contraexemplos-final.md', 'reports/analise-final.md', 'numeros-banca.md', 'validacao-usabilidade.md',
  'research/analise-viabilidade-final.md', 'research/avaliacao-multiagentes.md'];
export const dynamic = 'force-static';
export const dynamicParams = false;

export function generateStaticParams() {
  return paths.map((path) => ({ arquivo: path.split('/') }));
}

export async function GET(_request: Request, { params }: { params: Promise<{ arquivo: string[] }> }) {
  const name = (await params).arquivo.join('/');
  if (!paths.includes(name)) return new Response(null, { status: 404 });
  const file = name.startsWith('research/') ? resolve(process.cwd(), '../..', name) : resolve(process.cwd(), '../../docs', name);
  const contents = await readFile(file, 'utf8');
  return new Response(contents, { headers: { 'Content-Type': 'text/plain; charset=utf-8', 'X-Content-Type-Options': 'nosniff' } });
}
