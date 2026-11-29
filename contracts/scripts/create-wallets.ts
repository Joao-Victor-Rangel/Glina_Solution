// Cria as carteiras de teste da Sepolia e grava as chaves direto no keystore do Hardhat.
//
// Rode no seu próprio terminal (em contracts/): node scripts/create-wallets.ts
// A senha do keystore e a URL do RPC são digitadas de forma oculta. As chaves privadas nunca
// são impressas nem gravadas fora do keystore cifrado; o script só escreve endereços públicos:
//  - ignition/parameters/sepolia.local.json (papéis + políticas do exemplo), ignorado pelo Git;
//  - deployments/sepolia-wallets.json (endereços de todas as carteiras e o que cada uma faz).
// Carteiras exclusivas de teste: não envie valores reais para elas.
import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import { getConfigDir } from "@nomicfoundation/hardhat-utils/global-dir";

if (!process.stdin.isTTY || !process.stdout.isTTY) throw new Error("Rode este script num terminal interativo.");

const require = createRequire(import.meta.url);
const keystoreDir = dirname(require.resolve("@nomicfoundation/hardhat-keystore/package.json"));
const enc = await import(pathToFileURL(join(keystoreDir, "dist/src/internal/keystores/encryption.js")).href);

// Nome no keystore, papel e se precisa de SepoliaETH para os scripts.
const wallets = [
  ["deployer", "SEPOLIA_PRIVATE_KEY", "implanta os contratos (renuncia aos papéis no fim)", "0.5"],
  ["admin", "SEPOLIA_ADMIN_PRIVATE_KEY", "administração raiz", "0"],
  ["policyAdmin", "SEPOLIA_POLICY_ADMIN_PRIVATE_KEY", "gestor de políticas e tarifas", "0"],
  ["issuer", "SEPOLIA_ISSUER_PRIVATE_KEY", "emissor", "0.03"],
  ["redeemer", "SEPOLIA_REDEEMER_PRIVATE_KEY", "resgate", "0"],
  ["pauser", "SEPOLIA_PAUSER_PRIVATE_KEY", "pausa e listagem do mercado", "0"],
  ["registrar", "SEPOLIA_REGISTRAR_PRIVATE_KEY", "registrador de credenciais", "0.03"],
  ["attestor", "SEPOLIA_ATTESTOR_PRIVATE_KEY", "atestador de reservas", "0.03"],
  ["treasury", "SEPOLIA_TREASURY_PRIVATE_KEY", "tesouraria (recebe a tarifa)", "0"],
  ["smokeSender", "SEPOLIA_SMOKE_SENDER_PRIVATE_KEY", "R02: remetente", "0.01"],
  ["smokeRecipient", "SEPOLIA_SMOKE_RECIPIENT_PRIVATE_KEY", "R02: destinatário credenciado", "0"],
  ["smokeBlocked", "SEPOLIA_SMOKE_BLOCKED_PRIVATE_KEY", "R02: destinatário sem credencial", "0"],
  ["demoSeller", "SEPOLIA_DEMO_SELLER_PRIVATE_KEY", "demo: vendedor", "0.02"],
  ["demoBuyer", "SEPOLIA_DEMO_BUYER_PRIVATE_KEY", "demo: comprador", "0.02"],
] as const;
const roleNames = ["admin", "policyAdmin", "issuer", "redeemer", "pauser", "registrar", "attestor", "treasury"] as const;

const keystorePath = join(await getConfigDir(), "keystore.json");
const existing = await readFile(keystorePath, "utf8").then(JSON.parse, (error) => {
  if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
  throw error;
});

let keystore;
let masterKey;
if (existing) {
  console.log(`Keystore encontrado em ${keystorePath}.`);
  const password = await hidden("Senha do keystore: ");
  masterKey = enc.deriveMasterKeyFromKeystore({ password, encryptedKeystore: existing });
  enc.validateHmac({ masterKey, encryptedKeystore: existing });
  const taken = wallets.filter(([, key]) => enc.doesKeyExist({ masterKey, encryptedKeystore: existing, key }));
  if (taken.length) throw new Error(`O keystore já tem ${taken.map(([, key]) => key).join(", ")}. Nada foi alterado.`);
  await copyFile(keystorePath, `${keystorePath}.bak-${Date.now()}`);
  keystore = existing;
} else {
  console.log(`Criando o keystore do Hardhat em ${keystorePath}.`);
  let password = "";
  for (;;) {
    password = await hidden("Nova senha do keystore (mínimo 8 caracteres): ");
    if (password.length < 8) { console.log("Senha curta demais."); continue; }
    if (await hidden("Repita a senha: ") === password) break;
    console.log("As senhas não conferem.");
  }
  const created = enc.createMasterKey({ password });
  masterKey = created.masterKey;
  keystore = enc.createEmptyEncryptedKeystore(created);
}

const rpc = await hidden("URL HTTPS do Alchemy para Sepolia (oculta; Enter para pular): ");
if (rpc) {
  if (!/^https:\/\/\S+$/.test(rpc) || !/sepolia/i.test(rpc)) throw new Error("A URL deve começar com https:// e ser de Sepolia. Nada foi alterado.");
  if (enc.doesKeyExist({ masterKey, encryptedKeystore: keystore, key: "SEPOLIA_RPC_URL" })) {
    throw new Error("O keystore já tem SEPOLIA_RPC_URL. Nada foi alterado.");
  }
  keystore = enc.addSecretToKeystore({ masterKey, encryptedKeystore: keystore, key: "SEPOLIA_RPC_URL", value: rpc });
}

const addresses: Record<string, string> = {};
for (const [name, key] of wallets) {
  const privateKey = generatePrivateKey();
  addresses[name] = privateKeyToAccount(privateKey).address;
  keystore = enc.addSecretToKeystore({ masterKey, encryptedKeystore: keystore, key, value: privateKey });
}
await mkdir(dirname(keystorePath), { recursive: true });
await writeFile(keystorePath, JSON.stringify(keystore, null, 2) + "\n", { mode: 0o600 });

const root = fileURLToPath(new URL("..", import.meta.url));
const example = JSON.parse(await readFile(join(root, "ignition/parameters/sepolia.example.json"), "utf8"));
for (const role of roleNames) example.GlinaNexus[role] = addresses[role];
await writeFile(join(root, "ignition/parameters/sepolia.local.json"), JSON.stringify(example, null, 2) + "\n", { flag: "wx" });
await mkdir(join(root, "deployments"), { recursive: true });
await writeFile(join(root, "deployments/sepolia-wallets.json"), JSON.stringify({
  note: "Carteiras exclusivas de teste na Sepolia. Chaves no keystore do Hardhat deste computador.",
  wallets: Object.fromEntries(wallets.map(([name, key, role, fund]) => [name, { address: addresses[name], keystore: key, role, fundEth: fund }])),
}, null, 2) + "\n", { flag: "wx" });

console.log("\nCarteiras criadas. Chaves gravadas no keystore cifrado; nenhuma foi exibida.");
console.log(`RPC ${rpc ? "gravado como SEPOLIA_RPC_URL" : "não informado"}.`);
console.log("\nAbasteça pela MetaMask (SepoliaETH):");
for (const [name, , role, fund] of wallets) if (fund !== "0") console.log(`  ${fund.padEnd(5)} ETH -> ${addresses[name]}  (${name}: ${role})`);
console.log("\nArquivos: ignition/parameters/sepolia.local.json e deployments/sepolia-wallets.json");

async function hidden(question: string): Promise<string> {
  process.stdout.write(question);
  const stdin = process.stdin;
  stdin.setRawMode(true);
  stdin.resume();
  stdin.setEncoding("utf8");
  return await new Promise((resolve, reject) => {
    let value = "";
    const done = (error?: Error) => {
      stdin.off("data", onData);
      stdin.setRawMode(false);
      stdin.pause();
      process.stdout.write("\n");
      if (error) reject(error);
      else resolve(value.trim());
    };
    const onData = (chunk: string) => {
      for (const char of chunk) {
        if (char === "\r" || char === "\n") return done();
        if (char === "\u0003") return done(new Error("Cancelado. Nada foi alterado."));
        if (char === "\u0008" || char === "\u007f") value = value.slice(0, -1);
        else value += char;
      }
    };
    stdin.on("data", onData);
  });
}
