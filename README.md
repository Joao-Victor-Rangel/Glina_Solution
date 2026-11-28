# Glina Nexus — Espaço Financeiro Verificável

Projeto para o Hacklab Glina 2026, Desafio 9 (ativos tokenizados). Cotas de investimento e moedas tokenizadas fictícias com regras de compliance **dentro do próprio ativo**: nenhuma transferência sai do espaço admissível, mesmo fora da interface oficial. A especificação científica está em [`SPEC.md`](SPEC.md).

> **Dados fictícios.** Identidades, reservas, cotações e clientes são sintéticos. Nada aqui é oferta de investimento.

## O que existe

| Área | Onde | Resumo |
|---|---|---|
| Contratos | [`contracts/src`](contracts/src) | `IdentityRegistry` (credenciais sem dado civil), `RestrictedShare` (cotas, 0 casas), `TokenizedCurrency` (moedas, 2 casas, emissão condicionada ao lastro), `ReserveOracle` (atestações EIP-712), `SecondaryMarket` (oferta, proposta, aceite atômico em 3 pernas) |
| Testes | [`contracts/test`](contracts/test) | unitários, fuzz e invariantes (Hardhat 3, estilo Foundry); perfil `deep` |
| Verificação formal | [`verification`](verification) | modelo Z3 indutivo e especificações Certora CVL (ver [`docs/verificacao-formal.md`](docs/verificacao-formal.md)) |
| Economia | [`economics`](economics) | preço transparente (exemplo 6.1), deságio, barganha de Nash, matching, Digital Twin A/B/C |
| API | [`apps/api`](apps/api) | FastAPI: explicações em português, decodificação de erros, cotação |
| Web | [`apps/web`](apps/web) | Next.js + viem: carteira, mercado, compliance, lastro, Digital Twin, auditoria, explicações; modo demonstração sem contratos |
| Implantação | [`contracts/ignition`](contracts/ignition), [`contracts/scripts`](contracts/scripts), [`.github/workflows`](.github/workflows) | módulo Ignition, verificação de papéis, roteiro de evidências R02, CI; Sepolia só com confirmação explícita |
| Decisões | [`docs/adr`](docs/adr) | ponto único de movimentação (0001); correções da auditoria (0002) |
| Revisões | [`docs/review-log.md`](docs/review-log.md) | cada rodada de implementação e revisão adversarial |
| Requisitos | [`docs/task-matrix.md`](docs/task-matrix.md) | R01–R11 com critério de aceite e evidência |

## Como reproduzir

Requisitos: Node 24, Python 3.12, Git. Opcional para a checagem local do Certora: Java 21 e solc 0.8.28 (ver [`verification/certora/README.md`](verification/certora/README.md)).

```powershell
# Contratos: build, testes, fuzz ampliado, gas, ensaio de deploy local
cd contracts
npm ci
npx hardhat test solidity
npx hardhat test solidity --test-profile deep
npm run gas
npx hardhat ignition deploy ignition/modules/GlinaNexus.ts
node scripts/check-deploy.ts
node scripts/smoke-sepolia.ts   # padrão: rede local em processo
node scripts/demo-market.ts     # mercado + lastro (--asset=EUR|USD|GBP), rede local
node scripts/manifest.ts        # manifesto do deployment conferido

# Economia e Digital Twin
cd ../economics
python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pytest
.venv\Scripts\python -m glina_econ.twin --config twin/config_default.json --out twin/out/default

# Verificação formal (Z3)
cd ..
python -m venv verification/.venv; verification\.venv\Scripts\pip install z3-solver pytest hypothesis
verification\.venv\Scripts\python -m pytest verification/z3

# API e web
cd apps/api; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt pytest httpx; .venv\Scripts\python -m pytest
cd ../web; npm ci; npm run typecheck; npm test; npm run build; npm run dev   # http://localhost:3100
```

Variáveis de ambiente: [`.env.example`](.env.example) (sem valores reais). A chave do deployer fica no keystore do Hardhat (`npx hardhat keystore set SEPOLIA_PRIVATE_KEY`), nunca em arquivo.

## Resultados registrados (28/11/2026, commit da integração)

| Evidência | Resultado |
|---|---|
| Testes Solidity (padrão e `deep`) | 189 passing em cada perfil |
| Modelo Z3 | 918 checagens (provas por `unsat` da negação, não vacuidade e mutações por `sat`) |
| Certora | 14/14 configurações compilam e tipam localmente; **nenhuma regra executada no Prover** (acesso pendente) |
| Economia / API / web | 142 / 61 / 47 testes; build da web ok |
| Ensaio R02 local | sucesso e falha minerada na rede local (chain 31337) |

Os números acima foram reexecutados; os comandos e saídas estão em [`docs/review-log.md`](docs/review-log.md) e [`docs/reviews`](docs/reviews).

## Limitações

- **R02 em Sepolia ainda não executado:** os scripts estão prontos e protegidos; falta implantação autorizada e os dois hashes (sucesso e falha minerada).
- **Certora:** especificações escritas e revisadas por duas sessões independentes, mas só compiladas localmente. Z3 prova propriedades do **modelo abstrato**, não do bytecode. Fuzz e invariantes são amostras.
- **Confiança declarada:** administrador raiz, registrador, emissor, atestador e custodiante fictício (ver ADR 0002 e [`docs/integracao-servicos.md`](docs/integracao-servicos.md)). Renúncia do último admin congela a governança; o deploy externo deve usar multisig.
- **Digital Twin:** dados sintéticos; no cenário central a tarifa que maximiza só a margem da instituição elimina o P2P (resultado registrado, não forçado).
- **Mercado:** só aceita moedas com o bytecode exato de `TokenizedCurrency` desta compilação; com tarifa positiva, brutos abaixo de 50 centavos não negociam (teto efetivo de 2%).
- **UX:** teste com voluntários (SPEC 8) ainda não feito.

## Uso de IA

Ver [`docs/uso-de-ia.md`](docs/uso-de-ia.md).

## Licenças

Código do projeto: [MIT](LICENSE). Dependências principais: OpenZeppelin Contracts (MIT), forge-std (MIT/Apache-2.0), Hardhat (MIT), viem (MIT), Next.js (MIT), React (MIT), FastAPI (MIT), NumPy/SciPy (BSD), z3-solver (MIT). O certora-cli é ferramenta externa, não distribuída no repositório.
