import hre from "hardhat";
import { getAddress, getContract, type Address } from "viem";
import type { NetworkConnection } from "hardhat/types/network";
import GlinaNexus from "../../ignition/modules/GlinaNexus.ts";
import { defaults, externalParameters, requiredAddress } from "./deployment-parameters.ts";

export const SEPOLIA_CHAIN_ID = 11155111;

type Addresses = Record<"identity" | "share" | "brl" | "eur" | "usd" | "gbp" | "oracle" | "market", Address>;
type PublicClient = Awaited<ReturnType<NetworkConnection["viem"]["getPublicClient"]>>;

async function loadContracts(client: PublicClient, addresses: Addresses) {
  // getContractAt from the Hardhat plugin requires a default wallet, including for reads.
  const bind = async <Name extends string>(name: Name, address: Address) => getContract({
    address,
    abi: (await hre.artifacts.readArtifact(name)).abi,
    client,
  });
  const [identity, share, brl, eur, usd, gbp, oracle, market] = await Promise.all([
    bind("IdentityRegistry", addresses.identity),
    bind("RestrictedShare", addresses.share),
    bind("TokenizedCurrency", addresses.brl),
    bind("TokenizedCurrency", addresses.eur),
    bind("TokenizedCurrency", addresses.usd),
    bind("TokenizedCurrency", addresses.gbp),
    bind("ReserveOracle", addresses.oracle),
    bind("SecondaryMarket", addresses.market),
  ]);
  return { identity, share, brl, eur, usd, gbp, oracle, market };
}

const remoteNetworks = { read: "sepoliaRead", smoke: "sepoliaSmoke", demo: "sepoliaDemo" } as const;

export async function deploymentContext(remote: boolean, mode: keyof typeof remoteNetworks) {
  if (remote) {
    process.env.CONFIRM_DEPLOY = "yes";
    const params = await externalParameters();
    const deployer = requiredAddress(process.env.GLINA_DEPLOYER_ADDRESS, "GLINA_DEPLOYER_ADDRESS");
    const addresses = {
      identity: requiredAddress(process.env.GLINA_IDENTITY_REGISTRY_ADDRESS, "GLINA_IDENTITY_REGISTRY_ADDRESS"),
      share: requiredAddress(process.env.GLINA_RESTRICTED_SHARE_ADDRESS, "GLINA_RESTRICTED_SHARE_ADDRESS"),
      brl: requiredAddress(process.env.GLINA_BRL_ADDRESS, "GLINA_BRL_ADDRESS"),
      eur: requiredAddress(process.env.GLINA_EUR_ADDRESS, "GLINA_EUR_ADDRESS"),
      usd: requiredAddress(process.env.GLINA_USD_ADDRESS, "GLINA_USD_ADDRESS"),
      gbp: requiredAddress(process.env.GLINA_GBP_ADDRESS, "GLINA_GBP_ADDRESS"),
      oracle: requiredAddress(process.env.GLINA_RESERVE_ORACLE_ADDRESS, "GLINA_RESERVE_ORACLE_ADDRESS"),
      market: requiredAddress(process.env.GLINA_SECONDARY_MARKET_ADDRESS, "GLINA_SECONDARY_MARKET_ADDRESS"),
    };
    const connection = await hre.network.create(remoteNetworks[mode]);
    const client = await connection.viem.getPublicClient();
    if (await client.getChainId() !== SEPOLIA_CHAIN_ID) throw new Error("RPC com chain ID diferente de Sepolia.");
    const contracts = await loadContracts(client, addresses);
    return { connection, client, params, deployer, contracts };
  }

  const connection = await hre.network.create({
    network: "default",
    override: { throwOnTransactionFailures: false },
  });
  const client = await connection.viem.getPublicClient();
  if (await client.getChainId() !== 31337) throw new Error("A simulação exige a rede EDR em processo.");
  const [bootstrap] = await connection.viem.getWalletClients();
  const deployed = await connection.ignition.deploy(GlinaNexus, { parameters: { GlinaNexus: defaults } });
  const contracts = await loadContracts(client, contractAddresses(deployed));
  return { connection, client, params: defaults, deployer: getAddress(bootstrap.account.address), contracts };
}

export function contractAddresses(contracts: Record<keyof Addresses, { address: Address }>): Addresses {
  const { identity, share, brl, eur, usd, gbp, oracle, market } = contracts;
  return {
    identity: getAddress(identity.address), share: getAddress(share.address), brl: getAddress(brl.address),
    eur: getAddress(eur.address), usd: getAddress(usd.address), gbp: getAddress(gbp.address),
    oracle: getAddress(oracle.address), market: getAddress(market.address),
  };
}
