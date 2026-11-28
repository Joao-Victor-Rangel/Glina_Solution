import { createInterface } from "node:readline/promises";
import { keccak256, parseTransaction, recoverTransactionAddress, type TransactionSerialized } from "viem";
import type { HardhatHooks } from "hardhat/types/hooks";
import type { NetworkConnection } from "hardhat/types/network";

let approvals = Promise.resolve();

async function approveTransaction(method: string, payload: unknown) {
  if (!process.stdin.isTTY || !process.stdout.isTTY) {
    throw new Error("Sepolia exige aprovação de cada transação em terminal interativo.");
  }
  let summary = payload;
  if (method === "eth_sendRawTransaction") {
    const serializedTransaction = payload as TransactionSerialized;
    const { r, s, v, yParity, data, ...transaction } = parseTransaction(serializedTransaction);
    summary = {
      ...transaction,
      from: await recoverTransactionAddress({ serializedTransaction }),
      selector: data?.slice(0, 10),
      calldataHash: data && keccak256(data),
      hash: keccak256(serializedTransaction),
    };
  } else if (typeof payload === "object" && payload !== null && "data" in payload) {
    const { data, ...transaction } = payload as { data?: `0x${string}` };
    summary = { ...transaction, selector: data?.slice(0, 10), calldataHash: data && keccak256(data) };
  }
  console.log("Sepolia | transação pendente de aprovação", summary);
  const input = createInterface({ input: process.stdin, output: process.stdout });
  try {
    if (await input.question("Digite ENVIAR para autorizar esta transação em Sepolia: ") !== "ENVIAR") {
      throw new Error("Transação Sepolia recusada pelo operador.");
    }
  } finally {
    input.close();
  }
}

function assertExternalConfirmation(connection: NetworkConnection) {
  if (connection.networkConfig.type !== "http") return;
  if (!["sepolia", "sepoliaRead", "sepoliaSmoke", "sepoliaDemo"].includes(connection.networkName) ||
      process.env.CONFIRM_DEPLOY !== "yes") {
    throw new Error("RPC HTTP bloqueado. Sepolia exige CONFIRM_DEPLOY=yes.");
  }
  if (process.argv.includes("ignition")) {
    throw new Error("Para Sepolia, use scripts/deploy-sepolia.ts para validar a separação dos papéis.");
  }
  // Hardhat resolves an environment variable before consulting any keystore hook.
  for (const name of [
    "SEPOLIA_PRIVATE_KEY", "SEPOLIA_REGISTRAR_PRIVATE_KEY",
    "SEPOLIA_ISSUER_PRIVATE_KEY", "SEPOLIA_SMOKE_SENDER_PRIVATE_KEY",
    "SEPOLIA_ATTESTOR_PRIVATE_KEY", "SEPOLIA_DEMO_SELLER_PRIVATE_KEY", "SEPOLIA_DEMO_BUYER_PRIVATE_KEY",
  ]) {
    if (process.env[name] !== undefined) throw new Error(`Use o keystore Hardhat para ${name}.`);
  }
}

export default async function (): Promise<Partial<HardhatHooks["network"]>> {
  return {
    async newConnection(context, next) {
      const connection = await next(context);
      assertExternalConfirmation(connection);
      return connection;
    },
    async onRequest(context, connection, request, next) {
      if (connection.networkConfig.type === "http") {
        assertExternalConfirmation(connection);
        if (request.method === "eth_sendTransaction" || request.method === "eth_sendRawTransaction") {
          if (connection.networkName === "sepoliaRead") throw new Error("RPC somente leitura.");
          const payload = Array.isArray(request.params) ? request.params[0] : undefined;
          approvals = approvals.then(() => approveTransaction(request.method, payload));
          await approvals;
        }
      }
      return next(context, connection, request);
    },
  };
}
