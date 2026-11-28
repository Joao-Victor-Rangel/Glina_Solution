import { mkdir, readFile, writeFile } from 'node:fs/promises';

const directory = new URL('../src/abi/', import.meta.url);
const contracts = ['IdentityRegistry', 'RestrictedShare', 'TokenizedCurrency', 'ReserveOracle', 'SecondaryMarket'];
const artifacts = await Promise.all(contracts.map(async (name) => {
  const source = new URL(`../../../contracts/artifacts/src/${name}.sol/${name}.json`, import.meta.url);
  const { abi } = JSON.parse(await readFile(source, 'utf8'));
  if (!Array.isArray(abi) || !abi.length) throw new Error(`ABI ausente em ${name}`);
  return [name, abi];
}));
await mkdir(directory, { recursive: true });
await Promise.all(artifacts.map(([name, abi]) =>
  writeFile(new URL(`${name}.json`, directory), JSON.stringify(abi, null, 2) + '\n')));
