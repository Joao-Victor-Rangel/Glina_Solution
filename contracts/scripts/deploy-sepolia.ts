import hre from "hardhat";
import GlinaNexus from "../ignition/modules/GlinaNexus.ts";
import { checkDeployment } from "./lib/check-deployment.ts";
import { SEPOLIA_CHAIN_ID, contractAddresses, deploymentContext } from "./lib/deployment.ts";
import { assertSeparateDeployer, externalParameters, localAccounts } from "./lib/deployment-parameters.ts";

if (process.argv.includes("--confirm-sepolia")) {
  if (!process.stdin.isTTY || !process.stdout.isTTY) throw new Error("Abra um terminal interativo para Sepolia.");
  process.env.CONFIRM_DEPLOY = "yes";
  const params = await externalParameters();
  const connection = await hre.network.create("sepolia");
  try {
    const client = await connection.viem.getPublicClient();
    if (await client.getChainId() !== SEPOLIA_CHAIN_ID) throw new Error("RPC com chain ID diferente de Sepolia.");
    const [bootstrap] = await connection.viem.getWalletClients();
    const deployer = bootstrap.account.address;
    if (localAccounts.includes(deployer)) throw new Error("Deployer de simulação recusado em Sepolia.");
    assertSeparateDeployer(params, deployer);
    console.log("Sepolia | deployer e parâmetros revisados", { deployer, ...params });
    const contracts = await connection.ignition.deploy(GlinaNexus, {
      defaultSender: deployer,
      parameters: { GlinaNexus: params },
    });
    console.log("Sepolia | endereços implantados", contractAddresses(contracts));
    await checkDeployment({ connection, client, contracts, deployer, params });
  } finally {
    await connection.close();
  }
} else {
  const context = await deploymentContext(false, "read");
  try {
    await checkDeployment(context);
    console.log("Simulação local | endereços implantados", contractAddresses(context.contracts));
  } finally {
    await context.connection.close();
  }
}
