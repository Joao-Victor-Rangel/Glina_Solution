// Gera src/data/sepolia-estado.json: o estado do mercado na Sepolia registrado no deploy (tarifa do
// contrato, ofertas abertas e o último negócio liquidado), usado pelo Digital Twin quando a leitura ao
// vivo não responde. Uso: node scripts/sepolia-state.mjs  (rode de apps/web)
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = join(dirname(fileURLToPath(import.meta.url)), '..');
const deployments = join(web, '..', '..', 'contracts', 'deployments');
const load = (name) => JSON.parse(readFileSync(join(deployments, name), 'utf8'));

const manifest = load('sepolia-manifest.json');
const open = load('sepolia-oferta-aberta.json');
const demo = load('sepolia-demo-mercado.json');

const symbol = Object.fromEntries(['eur', 'usd', 'gbp'].map((key) => [manifest.addresses[key].toLowerCase(), key.toUpperCase()]));
const ofertas = open.offers.map((offer) => ({
  id: offer.offerId,
  moeda: symbol[offer.assetAddress.toLowerCase()] ?? offer.asset,
  unidades: Number(offer.quantity) / 100,
  preco_centavos: Number(offer.askPrice),
  expira: Number(offer.expiry),
  bloco: Math.max(...offer.steps.map((step) => Number(step.block))),
}));
const accept = demo.steps.find((step) => step.step === 'aceite' && step.status === 'success');
const quantity = Number(accept.balancesBefore.sellerAsset);
const ultimo = accept && {
  moeda: 'EUR',
  unidades: quantity / 100,
  preco_centavos: Math.round((Number(accept.gross) * 100) / quantity),
  tarifa_centavos: Number(accept.fee),
  bloco: Number(accept.block),
};

const state = {
  aviso: 'Gerado de contracts/deployments (registro do deploy na Sepolia). Não edite à mão.',
  rede: manifest.network,
  mercado: manifest.addresses.market,
  moedas: Object.fromEntries(Object.entries(symbol).map(([address, name]) => [name, address])),
  tarifa_bps: manifest.feeBps,
  bloco: Math.max(manifest.checkedAtBlock, ...ofertas.map((offer) => offer.bloco), ultimo?.bloco ?? 0),
  ofertas,
  ultimo_negocio: ultimo ?? null,
};
writeFileSync(join(web, 'src', 'data', 'sepolia-estado.json'), `${JSON.stringify(state, null, 1)}\n`);
console.log(`sepolia-estado.json: ${ofertas.length} oferta(s), tarifa ${state.tarifa_bps} bps, bloco ${state.bloco}`);
