import { defineConfig } from "hardhat/config";

export default defineConfig({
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
