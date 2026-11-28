import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import hre from "hardhat";
import { getTypesForEIP712Domain, hashDomain, keccak256, numberToHex, padHex, stringToHex, type Hex } from "viem";
import type { contractAddresses } from "./deployment.ts";

type ImmutableNode = { id: number; name: string; mutability?: string };
type BuildOutput = { output: { sources: Record<string, { ast: { nodes: { nodes?: ImmutableNode[] }[] } }> } };

export async function expectedDeploymentBytecode(addresses: ReturnType<typeof contractAddresses>, chainId: number) {
  const [identity, share, currency, oracle, market] = await Promise.all(
    ["IdentityRegistry", "RestrictedShare", "TokenizedCurrency", "ReserveOracle", "SecondaryMarket"]
      .map((name) => hre.artifacts.readArtifact(name)),
  );
  const currencyCodeHash = keccak256(currency.deployedBytecode);
  const domain = { name: "Glina ReserveOracle", version: "1", chainId, verifyingContract: addresses.oracle };
  const [oracleCode, marketCode] = await Promise.all([
    withImmutables(oracle, {
      _cachedDomainSeparator: hashDomain({ domain, types: { EIP712Domain: getTypesForEIP712Domain({ domain }) } }),
      _cachedChainId: numberToHex(chainId),
      _cachedThis: addresses.oracle,
      _hashedName: keccak256(stringToHex(domain.name)),
      _hashedVersion: keccak256(stringToHex(domain.version)),
      // OpenZeppelin ShortStrings encodes the text followed by its length in the last byte.
      _name: shortString(domain.name),
      _version: shortString(domain.version),
    }),
    withImmutables(market, { paymentToken: addresses.brl, currencyCodeHash }),
  ]);
  for (const artifact of [identity, share, currency]) {
    assert.equal(Object.keys(artifact.immutableReferences ?? {}).length, 0, `${artifact.contractName}: imutáveis não previstos.`);
  }
  return { identity: identity.deployedBytecode, share: share.deployedBytecode, brl: currency.deployedBytecode,
    eur: currency.deployedBytecode, usd: currency.deployedBytecode, gbp: currency.deployedBytecode,
    oracle: oracleCode, market: marketCode };
}

function shortString(value: string): Hex {
  return `${stringToHex(value, { size: 31 })}${numberToHex(Buffer.byteLength(value), { size: 1 }).slice(2)}`;
}

async function withImmutables(artifact: Awaited<ReturnType<typeof hre.artifacts.readArtifact>>, values: Record<string, Hex>) {
  assert(artifact.buildInfoId, `${artifact.contractName}: execute npm run build.`);
  const path = await hre.artifacts.getBuildInfoOutputPath(artifact.buildInfoId);
  assert(path, `${artifact.contractName}: saída do compilador ausente.`);
  const { output }: BuildOutput = JSON.parse(await readFile(path, "utf8"));
  const names = new Map(Object.values(output.sources).flatMap(({ ast }) =>
    ast.nodes.flatMap(({ nodes }) => (nodes ?? []).filter((node) => node.mutability === "immutable")
      .map((node) => [String(node.id), node.name] as const))));
  const code = Buffer.from(artifact.deployedBytecode.slice(2), "hex");
  const expected = new Set(Object.keys(values));
  for (const [id, references] of Object.entries(artifact.immutableReferences ?? {})) {
    const name = names.get(id);
    assert(name && expected.delete(name), `${artifact.contractName}: referência imutável imprevista (${id}).`);
    for (const { start, length } of references) {
      code.write(padHex(values[name], { size: length }).slice(2), start, length, "hex");
    }
  }
  assert.equal(expected.size, 0, `${artifact.contractName}: referências imutáveis ausentes.`);
  return `0x${code.toString("hex")}` as Hex;
}
