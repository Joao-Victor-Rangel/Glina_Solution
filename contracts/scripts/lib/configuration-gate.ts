import type { ConfigurationVariableHooks } from "hardhat/types/hooks";

export default async function (): Promise<Partial<ConfigurationVariableHooks>> {
  return {
    async fetchValue(context, variable, next) {
      const { name } = variable;
      if ((name.startsWith("SEPOLIA_") || name === "ETHERSCAN_API_KEY") &&
          process.env.CONFIRM_DEPLOY !== "yes") {
        throw new Error("RPC HTTP bloqueado. Sepolia exige CONFIRM_DEPLOY=yes.");
      }
      return next(context, variable);
    },
  };
}
