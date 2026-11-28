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
      fuzz: { runs: 1000 },
      invariant: { runs: 64, depth: 50 },
    },
  },
});
