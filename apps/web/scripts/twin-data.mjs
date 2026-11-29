// Gera src/data/twin-v2.json a partir das saídas do experimento v2 (economics/twin/out/v2).
// Uso: node scripts/twin-data.mjs  (rode de apps/web depois de rodar o experimento em Python)
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const web = join(dirname(fileURLToPath(import.meta.url)), '..');
const out = join(web, '..', '..', 'economics', 'twin', 'out', 'v2');
const summary = JSON.parse(readFileSync(join(out, 'web-summary.json'), 'utf8'));

function csv(name) {
  const [head, ...lines] = readFileSync(join(out, name), 'utf8').trim().split(/\r?\n/);
  const keys = head.split(',');
  return lines.map((line) => Object.fromEntries(line.split(',').map((value, i) => [keys[i], value])));
}

const round = (value, digits = 2) => Math.round(Number(value) * 10 ** digits) / 10 ** digits;
const breakeven = new Map(csv('breakeven.csv').filter((row) => Number(row.alfa) === 1).map((row) => [row.politica, row]));
const a = summary.politicas.find((policy) => policy.id === 'A').metricas;
const config = JSON.parse(readFileSync(join(out, '..', '..', 'config_v2.json'), 'utf8'));

const grade = summary.grade.map((row) => {
  const be = breakeven.get(row.id);
  if (!be) throw new Error(`breakeven.csv sem ${row.id}`);
  return {
    bps: row.tarifa_bps,
    margem: row.margem_liquida_brl,
    margem_ic: [round(be.dif_margem_ic95_inf), round(be.dif_margem_ic95_sup)],
    utilidade: row.utilidade_usuarios_brl,
    volume_p2p: row.volume_p2p_eur,
    atendidos: round(be.n_atendido_media),
    admitidos: round(be.n_admitido_media),
    be_atendido: round(be.be_por_atendido_brl),
  };
});

const data = {
  aviso: summary.aviso,
  comando: summary.comando,
  n_avaliacao: summary.n_avaliacao,
  n_calibracao: summary.n_calibracao,
  teto_contrato_bps: summary.teto_contrato_bps,
  A: { margem: a.margem_liquida_brl.media, utilidade: a.utilidade_usuarios_brl.media },
  anuidade: { desconto: config.desconto_breakeven, horizonte: config.horizonte_breakeven },
  cenarios: config.cenarios_valor
    .filter((c) => c.valor_ciclo_novo && !c.valor_ciclo_base)
    .map((c) => ({ nome: c.nome, descricao: c.descricao, valor: c.valor_ciclo_novo, retencao: c.retencao_novo })),
  grade,
  sensibilidade: {
    bps: summary.teto_contrato_bps,
    modelo: config.modelo,
    linhas: summary.sensibilidade_D_central.map((row) => ({
      parametro: row.parametro, valor: row.valor, margem: row.dif_margem,
      margem_ic: [row.dif_margem_ic95_inf, row.dif_margem_ic95_sup], utilidade: row.dif_utilidade,
    })),
  },
};
writeFileSync(join(web, 'src', 'data', 'twin-v2.json'), `${JSON.stringify(data, null, 1)}\n`);
console.log(`twin-v2.json: ${grade.length} tarifas, ${data.sensibilidade.linhas.length} linhas de sensibilidade`);
