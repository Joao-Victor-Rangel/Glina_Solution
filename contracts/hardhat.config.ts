import ignition from "@nomicfoundation/hardhat-ignition-viem";
import keystore from "@nomicfoundation/hardhat-keystore";
import verify from "@nomicfoundation/hardhat-verify";
import { configVariable, defineConfig } from "hardhat/config";
import { definePlugin } from "hardhat/plugins";

const externalNetworkGate = definePlugin({
  id: "glina-external-network-gate",
  hookHandlers: {
    network: () => import("./scripts/lib/network-gate.ts"),
    configurationVariables: () => import("./scripts/lib/configuration-gate.ts"),
  },
});

const sepolia = {
  type: "http",
  chainType: "l1",
  chainId: 11155111,
  url: configVariable("SEPOLIA_RPC_URL"),
  accounts: [configVariable("SEPOLIA_PRIVATE_KEY")],
  timeout: 30_000,
} as const;

const nightly = process.env.GLINA_NIGHTLY === "yes";

export default defineConfig({
  // ignition-viem already loads ignition and hardhat-viem.
  plugins: [ignition, keystore, verify, externalNetworkGate],
  networks: {
    sepolia: { ...sepolia, accounts: [...sepolia.accounts] },
    sepoliaRead: { ...sepolia, accounts: [] },
    sepoliaSmoke: {
      ...sepolia,
      accounts: [
        configVariable("SEPOLIA_REGISTRAR_PRIVATE_KEY"),
        configVariable("SEPOLIA_ISSUER_PRIVATE_KEY"),
        configVariable("SEPOLIA_SMOKE_SENDER_PRIVATE_KEY"),
      ],
    },
  },
  verify: { etherscan: { apiKey: configVariable("ETHERSCAN_API_KEY") } },
  solidity: {
    version: "0.8.28",
    settings: { optimizer: { enabled: true, runs: 200 } },
  },
  paths: {
    sources: "src",
    tests: { solidity: "test" },
  },
  test: {
    solidity: {
      fuzz: { runs: nightly ? 10_000 : 1000 },
      invariant: { runs: nightly ? 256 : 64, depth: nightly ? 100 : 50 },
    },
  },
});
