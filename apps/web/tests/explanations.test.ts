import { describe, expect, it } from 'vitest';
import { encodeErrorResult, zeroHash, type Hex } from 'viem';
import { demoUnapproved } from '../src/data/demo';
import { abis } from '../src/lib/contracts';
import { catalogErrors, explainFailure, explainRevert, unknownExplanation } from '../src/lib/explanations';

const vectors = [
  ['share', 'TokenPaused', []],
  ['share', 'WalletNotApproved', [demoUnapproved]],
  ['share', 'LockupActive', [20n, 50n]],
  ['currency', 'ReserveStale', [100n, 101n]],
  ['currency', 'InsufficientCoverage', [900n, 800n]],
  ['market', 'SettlementBlocked', [2, 3]],
  ['oracle', 'UnauthorizedAttestor', [demoUnapproved]],
] as const;

describe('Explicações de falhas', () => {
  it.each(vectors)('decodifica %s.%s usando a ABI', (contract, errorName, args) => {
    const data = encodeErrorResult({ abi: abis[contract], errorName, args });
    const expected = catalogErrors.find(({ codigo }) => codigo === errorName);
    expect(expected).toBeDefined();
    expect(explainRevert(data)).toEqual(expected);
    expect(explainFailure({ cause: { data } })).toEqual(expected);
    expect(JSON.stringify(explainRevert(data)).toLowerCase()).not.toContain(demoUnapproved.toLowerCase());
  });

  it('explica a falta de papel administrativo sem revelar os argumentos do erro herdado', () => {
    const data = encodeErrorResult({ abi: abis.share, errorName: 'AccessControlUnauthorizedAccount',
      args: [demoUnapproved, zeroHash] });
    expect(explainRevert(data).titulo).toBe('Sua carteira não tem a permissão necessária');
    expect(JSON.stringify(explainRevert(data))).not.toContain(demoUnapproved);
  });

  it.each(['0xdeadbeef', '0x123', 'entrada inválida', '0x', '0xffffffffffffffff00'] satisfies string[])(
    'trata dado desconhecido ou inválido %s', (input) => {
      expect(explainRevert(input)).toEqual(unknownExplanation);
    },
  );

  it('rejeita argumentos ABI não canônicos', () => {
    const data = encodeErrorResult({ abi: abis.share, errorName: 'WalletNotApproved', args: [demoUnapproved] });
    const nonCanonical = `${data.slice(0, 10)}ff${data.slice(12)}` as Hex;
    expect(explainRevert(nonCanonical)).toEqual(unknownExplanation);
  });
});
