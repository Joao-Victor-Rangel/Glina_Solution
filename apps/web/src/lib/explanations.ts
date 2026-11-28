import { BaseError, ContractFunctionRevertedError, decodeErrorResult, encodeErrorResult, toFunctionSelector, type Hex } from 'viem';
import catalog from '../data/explicacoes.json';
import { abis } from './contracts';

export const reasons = catalog.motivos;
export const catalogErrors = catalog.erros;
export type Explanation = Pick<(typeof catalogErrors)[number], 'codigo' | 'titulo' | 'explicacao' | 'acao_sugerida' | 'quem_resolve' | 'severidade'>;
export const unknownExplanation: Explanation = {
  codigo: 'FALHA_DESCONHECIDA',
  titulo: 'Não foi possível identificar a falha',
  explicacao: 'A operação não foi concluída ou a carteira não informou o motivo.',
  acao_sugerida: 'Confira a conexão e os dados da operação. Se persistir, consulte o gestor.',
  quem_resolve: 'investidor',
  severidade: 'aviso',
};
const roleError: Explanation = {
  codigo: 'AccessControlUnauthorizedAccount',
  titulo: 'Sua carteira não tem a permissão necessária',
  explicacao: 'Só carteiras autorizadas podem executar esta ação de gestão.',
  acao_sugerida: 'Verifique qual carteira está conectada ou consulte o gestor.',
  quem_resolve: 'gestor',
  severidade: 'bloqueio',
};
const inheritedErrors = [
  ['AccessControlUnauthorizedAccount(address,bytes32)', roleError],
  ['ERC20InsufficientAllowance(address,uint256,uint256)', {
    ...catalog.motivos.find(({ codigo }) => codigo === 'INSUFFICIENT_ALLOWANCE')!, codigo: 'ERC20InsufficientAllowance',
  }],
] as const;

export function explainReason(reason: number | string): Explanation {
  return reasons.find((item) => item.indice === reason || item.codigo === reason) ?? unknownExplanation;
}

export function explainNamedError(name: string): Explanation {
  return catalogErrors.find((item) => item.codigo === name) ??
    inheritedErrors.find(([, item]) => item.codigo === name)?.[1] ?? unknownExplanation;
}

export function explainRevert(input: string): Explanation {
  const body = input.trim().replace(/^0x/i, '').toLowerCase();
  if (body.length > 512 || !/^(?:[0-9a-f]{2}){4,}$/.test(body)) return unknownExplanation;
  const selector = `0x${body.slice(0, 8)}`;
  const entry = catalogErrors.find((item) => item.seletor === selector) ??
    inheritedErrors.find(([signature]) => toFunctionSelector(signature) === selector)?.[1];
  if (!entry) return unknownExplanation;
  const data: Hex = `0x${body}`;
  for (const abi of Object.values(abis)) {
    try {
      const { errorName, args } = decodeErrorResult({ abi, data });
      if (errorName === entry.codigo && encodeErrorResult({ abi, errorName, args }).toLowerCase() === data) {
        // Os argumentos podem conter dados de outras carteiras. Só o catálogo chega à interface.
        return entry;
      }
    } catch {
      // O seletor pode pertencer a outro contrato.
    }
  }
  return unknownExplanation;
}

export class OperationError extends Error {
  constructor(readonly explanation: Explanation) {
    super(explanation.titulo);
  }
}

export function explainFailure(error: unknown): Explanation {
  if (error instanceof OperationError) return error.explanation;
  const revert = error instanceof BaseError
    ? error.walk((cause) => cause instanceof ContractFunctionRevertedError)
    : undefined;
  if (revert instanceof ContractFunctionRevertedError && revert.raw) return explainRevert(revert.raw);

  const queue: unknown[] = [error];
  const visited = new Set<object>();
  while (queue.length && visited.size < 16) {
    const current = queue.shift();
    if (typeof current === 'string' && /^0x/i.test(current)) {
      const explanation = explainRevert(current);
      if (explanation !== unknownExplanation) return explanation;
    }
    if (!current || typeof current !== 'object' || visited.has(current)) continue;
    visited.add(current);
    const value = current as Record<string, unknown>;
    if (value.code === 4001 || value.name === 'UserRejectedRequestError') {
      return {
        ...unknownExplanation, codigo: 'ASSINATURA_CANCELADA', titulo: 'Assinatura cancelada',
        explicacao: 'A carteira cancelou a solicitação.', acao_sugerida: 'Volte à operação para tentar novamente.',
      };
    }
    queue.push(value.cause, value.data, value.originalError, value.error, value.return);
  }
  return unknownExplanation;
}
