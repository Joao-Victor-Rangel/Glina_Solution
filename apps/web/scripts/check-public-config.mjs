import nextEnv from '@next/env';
import { fileURLToPath } from 'node:url';
import manifest from '../src/data/deployment-t1.json' with { type: 'json' };
import { validatePublicConfig } from '../src/deployment-config.ts';

const webRoot = fileURLToPath(new URL('../', import.meta.url));
let failedToLoad = false;
const { combinedEnv } = nextEnv.loadEnvConfig(webRoot, false, {
  info() {},
  error() { failedToLoad = true; },
});
const { errors } = validatePublicConfig(combinedEnv, manifest);
if (failedToLoad) {
  console.error('Falha ao carregar a configuração de ambiente da web.');
  process.exitCode = 1;
} else if (errors.length) {
  console.error(`Configuração pública recusada: ${errors.join(', ')}.`);
  process.exitCode = 1;
} else {
  console.log('Configuração pública validada.');
}
