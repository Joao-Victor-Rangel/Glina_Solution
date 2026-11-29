import { randomBytes } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { validatePublicConfig } from '../src/deployment-config';

const address = () => `0x${randomBytes(20).toString('hex')}`;
const share = address();
const manifest = { chainId: 11155111, addresses: { share, eur: address() } };
const env = { NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS: share.toUpperCase().replace(/^0X/, '0x') };

describe('Configuração pública antes da compilação', () => {
  it('permite demonstração com o manifesto T1 vazio e as variáveis reservadas vazias', () => {
    expect(validatePublicConfig({ NEXT_PUBLIC_API_URL: '', NEXT_PUBLIC_RPC_URL: ' ' }, {
      chainId: 11155111, addresses: {},
    })).toMatchObject({ isDemo: true, errors: [], addresses: {} });
  });

  it('permite uma configuração parcial quando o endereço corresponde ao contrato da T1', () => {
    expect(validatePublicConfig(env, manifest)).toMatchObject({
      isDemo: false, errors: [], addresses: { RestrictedShare: share },
    });
  });

  it.each(['0x1234', '0x' + '0'.repeat(40), address()])('recusa endereço inválido ou divergente (%s)', (value) => {
    const result = validatePublicConfig({ NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS: value }, manifest);
    expect(result.errors).toContain('NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS');
    expect(result.addresses).toEqual({});
  });

  it('recusa endereços trocados, ausentes no manifesto ou em rede diferente', () => {
    expect(validatePublicConfig({ NEXT_PUBLIC_EUR_ADDRESS: share }, manifest).errors).toContain('NEXT_PUBLIC_EUR_ADDRESS');
    expect(validatePublicConfig(env, { chainId: 11155111, addresses: {} }).errors)
      .toContain('NEXT_PUBLIC_RESTRICTED_SHARE_ADDRESS');
    expect(validatePublicConfig(env, { ...manifest, chainId: 31337 }).errors).toContain('deployment-t1.json');
    expect(validatePublicConfig({ ...env, NEXT_PUBLIC_CHAIN_ID: '31337' }, manifest).errors)
      .toContain('NEXT_PUBLIC_CHAIN_ID');
  });

  it('recusa manifesto malformado, endereços zero e endereços repetidos entre contratos', () => {
    for (const addresses of [{ share: 'inválido' }, { share: '0x' + '0'.repeat(40) }, { share, eur: share }, null]) {
      const result = validatePublicConfig(env, { chainId: 11155111, addresses });
      expect(result.errors).toContain('deployment-t1.json');
      expect(result.addresses).toEqual({});
    }
  });

  it('recusa valores públicos fora do conjunto aprovado sem incluí-los no diagnóstico', () => {
    const value = randomBytes(18).toString('hex');
    expect(validatePublicConfig({
      NEXT_PUBLIC_EXPLORER_URL: `https://sepolia.etherscan.io/${value}`,
      NEXT_PUBLIC_DESCONHECIDA: value,
      NEXT_PUBLIC_RPC_URL: value,
    }, manifest).errors).toEqual(['NEXT_PUBLIC_EXPLORER_URL', 'NEXT_PUBLIC_DESCONHECIDA', 'NEXT_PUBLIC_RPC_URL']);
    expect(validatePublicConfig({ NEXT_PUBLIC_EXPLORER_URL: 'https://sepolia.etherscan.io/' }, manifest).errors).toEqual([]);
  });

  it('aceita a origem https da API e recusa caminho, credenciais, consulta ou http remoto', () => {
    expect(validatePublicConfig({ ...env, NEXT_PUBLIC_API_URL: 'https://api.exemplo.app/' }, manifest))
      .toMatchObject({ errors: [], apiUrl: 'https://api.exemplo.app' });
    expect(validatePublicConfig({ NEXT_PUBLIC_API_URL: 'http://localhost:8000' }, manifest).apiUrl)
      .toBe('http://localhost:8000');
    for (const value of ['http://api.exemplo.app', 'https://api.exemplo.app/v1', 'https://u:p@api.exemplo.app',
      'https://api.exemplo.app/?x=1', 'https://api.exemplo.app/#a', 'javascript:alert(1)', 'api.exemplo.app']) {
      const result = validatePublicConfig({ ...env, NEXT_PUBLIC_API_URL: value }, manifest);
      expect(result.errors).toEqual(['NEXT_PUBLIC_API_URL']);
      expect(result.apiUrl).toBeUndefined();
      expect(result.addresses).toEqual({});
    }
  });

  it('aceita só os nomes exatos das variáveis de sistema da Vercel', () => {
    expect(validatePublicConfig({
      NEXT_PUBLIC_VERCEL_OBSERVABILITY_CLIENT_CONFIG: '{}', NEXT_PUBLIC_VERCEL_ENV: 'preview',
      NEXT_PUBLIC_VERCEL_GIT_COMMIT_SHA: 'abc',
    }, manifest).errors).toEqual([]);
    expect(validatePublicConfig({ NEXT_PUBLIC_VERCEL_SEGREDO: 'x' }, manifest).errors).toEqual(['NEXT_PUBLIC_VERCEL_SEGREDO']);
  });
});
