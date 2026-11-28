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
    // scripts/demo-market.ts: mercado e lastro com carteiras fictícias dedicadas.
    sepoliaDemo: {
      ...sepolia,
      accounts: [
        configVariable("SEPOLIA_REGISTRAR_PRIVATE_KEY"),
        configVariable("SEPOLIA_ISSUER_PRIVATE_KEY"),
        configVariable("SEPOLIA_ATTESTOR_PRIVATE_KEY"),
        configVariable("SEPOLIA_DEMO_SELLER_PRIVATE_KEY"),
        configVariable("SEPOLIA_DEMO_BUYER_PRIVATE_KEY"),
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
      // Perfil "deep" usado no nightly: npx hardhat test solidity --test-profile deep
      profiles: {
        default: {
          fuzz: { runs: 1000 },
          invariant: { runs: 64, depth: 50 },
        },
        deep: {
          fuzz: {
            runs: 10_000,
            seed: "0x501f9d6ffeb87ba96742e8dd2ae60f5c2adc6b478ea59f97a1c1f62211281028",
            workers: 1,
          },
          invariant: { runs: 256, depth: 100 },
        },
      },
    },
  },
});
