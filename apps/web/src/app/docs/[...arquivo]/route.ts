import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const paths = ['reports/gas.md', 'review-log.md', 'privacidade-onchain.md', 'reviews/round-prover-1.md', 'reviews/round-prover-2.md'];
export const dynamic = 'force-static';
export const dynamicParams = false;

export function generateStaticParams() {
  return paths.map((path) => ({ arquivo: path.split('/') }));
}

export async function GET(_request: Request, { params }: { params: Promise<{ arquivo: string[] }> }) {
  const name = (await params).arquivo.join('/');
  if (!paths.includes(name)) return new Response(null, { status: 404 });
  const contents = await readFile(resolve(process.cwd(), '../../docs', name), 'utf8');
  return new Response(contents, { headers: { 'Content-Type': 'text/plain; charset=utf-8', 'X-Content-Type-Options': 'nosniff' } });
}
