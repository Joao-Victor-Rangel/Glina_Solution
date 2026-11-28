import { mkdir, readFile, writeFile } from 'node:fs/promises';

// Os CSVs do Twin têm um registro por linha. As alterações de estresse são JSON entre aspas.
export function parseCsv(csv) {
  const lines = csv.trimEnd().split(/\r?\n/);
  const columns = lines.shift().split(',');
  return lines.map((line) => {
    const fields = Array.from((',' + line).matchAll(/,(?:"((?:[^"]|"")*)"|([^",]*))(?=,|$)/g),
      ([, quoted, plain]) => quoted === undefined ? plain : quoted.replaceAll('""', '"'));
    if (fields.length !== columns.length) throw new Error(`Registro CSV inválido: ${line}`);
    return Object.fromEntries(columns.map((column, index) => [column, fields[index]]));
  });
}

const input = new URL('../../../economics/twin/out/default/', import.meta.url);
const output = new URL('../src/data/', import.meta.url);
const files = ['resumo', 'sensibilidade', 'estresse', 'calibracao'];
const datasets = await Promise.all(files.map(async (name) => [
  name, parseCsv(await readFile(new URL(`${name}.csv`, input), 'utf8')),
]));
await mkdir(output, { recursive: true });
await writeFile(new URL('twin.json', output), JSON.stringify(Object.fromEntries(datasets), null, 2) + '\n');
