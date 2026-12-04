# Nexus_AI — Espaço Financeiro Verificável

Projeto para o Hacklab Glina 2026, Desafio 9 (ativos tokenizados). Cotas de investimento e moedas tokenizadas fictícias com regras de compliance **dentro do próprio ativo**: nenhuma transferência sai do espaço admissível, mesmo fora da interface oficial. A especificação científica está em [`SPEC.md`](SPEC.md).

> **Dados fictícios.** Identidades, reservas, cotações e clientes são sintéticos. Nada aqui é oferta de investimento.

## Links públicos

| O quê | Onde |
|---|---|
| Site (Vercel, lê os contratos da Sepolia) | https://nexus-ai-glina.vercel.app (o endereço antigo, https://glina-nexus.vercel.app, redireciona para cá) |
| API (Railway, FastAPI) | https://api-production-929dd47c.up.railway.app/health |
| Manifesto do deployment Sepolia | [`contracts/deployments/sepolia-manifest.json`](contracts/deployments/sepolia-manifest.json) |

Contratos na Sepolia (chain 11155111), implantados do commit `050e980` e conferidos por `check-deploy` (papéis, políticas, oráculo, listagens e bytecode exato):

| Contrato | Endereço |
|---|---|
| IdentityRegistry | [0x19988cd58879e14E502E9CDc12B00Dc39701e31C](https://sepolia.etherscan.io/address/0x19988cd58879e14E502E9CDc12B00Dc39701e31C) |
| RestrictedShare | [0xC27Cc9955DeB7621b9A561f3a307088573e680F0](https://sepolia.etherscan.io/address/0xC27Cc9955DeB7621b9A561f3a307088573e680F0) |
| BRL | [0x80f72cdD8137672d1DFE18bCC77dbCE3f7f40Ad0](https://sepolia.etherscan.io/address/0x80f72cdD8137672d1DFE18bCC77dbCE3f7f40Ad0) |
| EUR | [0xf9648770649Ee65691a020735Af0F27252fE1a29](https://sepolia.etherscan.io/address/0xf9648770649Ee65691a020735Af0F27252fE1a29) |
| USD | [0x595975c215fdaaF97d4B24A0A657618E25b2dC29](https://sepolia.etherscan.io/address/0x595975c215fdaaF97d4B24A0A657618E25b2dC29) |
| GBP | [0x43B051915B58291364DC60BC0Fc7F8Ec3781eC75](https://sepolia.etherscan.io/address/0x43B051915B58291364DC60BC0Fc7F8Ec3781eC75) |
| ReserveOracle | [0x6AF1E92C3a59f9f60F75407C00BD9a7081aB27B7](https://sepolia.etherscan.io/address/0x6AF1E92C3a59f9f60F75407C00BD9a7081aB27B7) |
| SecondaryMarket | [0xb41B316D3f1295071AB24a540174B473B7194994](https://sepolia.etherscan.io/address/0xb41B316D3f1295071AB24a540174B473B7194994) |

## O que existe

| Área | Onde | Resumo |
|---|---|---|
| Contratos | [`contracts/src`](contracts/src) | `IdentityRegistry` (credenciais sem dado civil), `RestrictedShare` (cotas, 0 casas), `TokenizedCurrency` (moedas, 2 casas, emissão condicionada ao lastro), `ReserveOracle` (atestações EIP-712), `SecondaryMarket` (oferta, proposta, aceite atômico em 3 pernas) |
| Testes | [`contracts/test`](contracts/test) | unitários, fuzz e invariantes (Hardhat 3, estilo Foundry); perfil `deep` |
| Verificação formal | [`verification`](verification) | modelo Z3 indutivo e especificações Certora CVL (ver [`docs/verificacao-formal.md`](docs/verificacao-formal.md)) |
| Economia | [`economics`](economics) | preço transparente (exemplo 6.1), deságio, barganha de Nash, matching, Digital Twin A/B/C |
| API | [`apps/api`](apps/api) | FastAPI: explicações em português, decodificação de erros, cotação |
| Web | [`apps/web`](apps/web) | Next.js + viem: carteira, mercado, compliance, lastro, Digital Twin, auditoria, explicações; lê os contratos da Sepolia pelo manifesto e cai no modo demonstração sem endereços |
| Implantação | [`contracts/ignition`](contracts/ignition), [`contracts/scripts`](contracts/scripts), [`.github/workflows`](.github/workflows) | módulo Ignition, verificação de papéis, roteiro de evidências R02, CI; Sepolia só com confirmação explícita |
| Digital Twin ao vivo | [`apps/web/src/components/twin-lab.tsx`](apps/web/src/components/twin-lab.tsx) | tela Digital Twin: réplica do modelo de agentes animada no navegador (mesmos clientes em A e na negociação entre usuários), tarifa de 0 a 200 bps ligada aos resultados oficiais do experimento v2, calculadora do valor de novos clientes e sensibilidade; recomendação de tarifa por objetivo (margem, valor, total, clientes, volume) com piso de proteção aos clientes, empates e intervalo da margem ([`twin-advisor.tsx`](apps/web/src/components/twin-advisor.tsx)); opção de começar do estado da Sepolia (ofertas abertas viram vendedores reais na rodada P2P), lido só quando o usuário liga a opção, pelo RPC público sem chave `ethereum-sepolia-rpc.publicnode.com`, com volta ao registro do deploy (`apps/web/scripts/sepolia-state.mjs`); o link para o Escritório leva o bloco, a tarifa do contrato e as ofertas usadas, que ficam no mandato de intenção e na ficha com o passo a passo para conferir no contrato ([`lib/chain-origin.ts`](apps/web/src/lib/chain-origin.ts)); dados gerados por `apps/web/scripts/twin-data.mjs` |
| Mesa de negociação com IA | [`apps/api/glina_api/negociacao.py`](apps/api/glina_api/negociacao.py) | SPEC seções 6.3 e 7 na tela Mercado: agentes do vendedor e do comprador barganham, cada um com o próprio limite; o servidor arbitra os lances e mostra a faixa viável e o ponto de Nash; ninguém assina pela IA; detalhes em [`docs/uso-de-ia.md`](docs/uso-de-ia.md) |
| Escritório de câmbio | [`apps/web/src/components/office.tsx`](apps/web/src/components/office.tsx) | tela `/mercado/escritorio`: o pedido (ex.: 100 EUR e 50 USD com teto total) vira uma equipe de mesas que negociam em paralelo e dividem um orçamento; o coordenador ([`lib/office.ts`](apps/web/src/lib/office.ts)) reserva cada acordo em centavos, recusa o que passa do teto e renegocia só aquela mesa com o saldo; revisão por versão do plano, aceite bloqueado com credencial revogada (nada se move) e ficha de execução com SHA-256. A regra das mesas ([`lib/desk.ts`](apps/web/src/lib/desk.ts)) é a mesma da API e repete os lances dela; com IA, usa a API e cai na regra se ela falhar. Abre com a rodada e a tarifa do Digital Twin (`?semente=&bps=`). Equipes prontas, políticas visíveis por mesa (o piso do vendedor fica privado), coordenador com linha do tempo, mandato de intenção e mandato do carrinho encadeados por SHA-256 na ficha (no estilo AP2) e comparação regra contra IA contra a barganha de Nash de cada mesa |
| Mercado sem carteira | [`apps/web/src/components/market.tsx`](apps/web/src/components/market.tsx) | Simulação guiada no navegador (oferta, proposta, aceite e recibo) para quem chega sem MetaMask, e leitura das ofertas reais da Sepolia por RPC público |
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
| Testes Solidity (padrão e `deep`) | 189 passing em cada perfil (199 no perfil padrão em 03/12/2026) |
| Modelo Z3 | 918 checagens (provas por `unsat` da negação, não vacuidade e mutações por `sat`); 930 consultas e 112 controles depois da T4 revisada |
| Certora | 16/16 configurações compilam e tipam localmente. No Prover clássico (29/11/2026, franquia gratuita, sem hipóteses otimistas): **94 de 161 regras e invariantes provados** nas seis cenas e 6 de 8 mutantes mortos ([rodada Prover-2](docs/reviews/round-prover-2.md); [rodada Prover-1](docs/reviews/round-prover-1.md): 70 de 159) |
| Economia / API / web | 142 / 61 / 91 testes; build da web ok (237 / 126 / 97 em 03/12/2026) |
| Ensaio R02 local | sucesso e falha minerada na rede local (chain 31337) |
| R02 em Sepolia | [transferência permitida](https://sepolia.etherscan.io/tx/0x93748ffb008c35368921aea2e706e08b2c2023b1a0f66eb89681289d645e1473) e [transferência para carteira sem credencial, revertida](https://sepolia.etherscan.io/tx/0x018a0a306f5966b81f1d983b2c906fb7a3a602d4f8252de13faed8cf0fbd8d86) ([evidências](contracts/deployments/sepolia-evidencias.json)) |
| Mercado e lastro em Sepolia (EUR) | [aceite atômico](https://sepolia.etherscan.io/tx/0x830ccbef574e7a13410233a2d167685c1cc5b55bee00a054ef992ccfd3c3ad63) de 100,00 EUR a 5,85 (bruto 585,00 BRL, tarifa 5,85); [atestação de déficit](https://sepolia.etherscan.io/tx/0xe2fcffd9f728bb5fc65bf2de904baae9eabbdaa91d8426ee9492e4439df00503), [emissão revertida](https://sepolia.etherscan.io/tx/0xea6442a4cefe2537fbdfab0c30aab2da84fd7bf31cef59c46cb8b67f4bbeec66) (motivo 15) e [cobertura restaurada](https://sepolia.etherscan.io/tx/0x2ddf53ec97c483b7c95721a142854e7986ad0b477795f2458f2f4b2d7ec0ea47) ([evidências](contracts/deployments/sepolia-demo-mercado.json)) |
| API publicada | `node scripts/smoke-api.mjs https://api-production-929dd47c.up.railway.app` → 12/12 verificações |

Os números acima foram reexecutados; os comandos e saídas estão em [`docs/review-log.md`](docs/review-log.md) e [`docs/reviews`](docs/reviews).

**Atualização de 03/12/2026 (análise final).** Os números desta data foram reexecutados ou lidos das transcrições:

- 199 testes Solidity, 237 testes de economia, 126 testes de API e 97 testes da web, todos passando;
- Z3 com 930 consultas e 112 controles, sem divergências (T4 revisada);
- runtime das 8 implantações na Sepolia igual aos artefatos dos fontes verificados.

Os cinco contraexemplos restantes do Prover foram classificados como artefatos de modelo ou de especificação, cada um com teste concreto, e a contagem 94/161 não mudou. Detalhes em:

- [triagem dos contraexemplos](docs/reviews/contraexemplos-final.md)
- [viabilidade com LTV e CAC](research/analise-viabilidade-final.md)
- [avaliação da mesa de negociação](research/avaliacao-multiagentes.md)
- [números para a banca](docs/numeros-banca.md)

## Limitações

- **Sepolia com carteiras simples:** cada papel usa uma carteira própria (EOA) gerada para o teste; um deploy fora da rede de teste deve usar multisig (ADR 0002).
- **Certora:** no Prover, o lastro na emissão e a atomicidade do aceite estão em timeout, o rollback de falha tardia, `attestationChecks`, `marketGovernance` e `wellFormedOffer` têm contraexemplo, classificado como artefato de modelo ou de especificação, mas continuam sem prova. Os invariantes de conservação estão provados só na cena das cotas (na moeda, a sanidade acusa `require` redundante). Detalhes na [rodada Prover-2](docs/reviews/round-prover-2.md). Z3 prova propriedades do **modelo abstrato**, não do bytecode. Fuzz e invariantes são amostras.
- **Confiança declarada:** administrador raiz, registrador, emissor, atestador e custodiante fictício (ver ADR 0002 e [`docs/integracao-servicos.md`](docs/integracao-servicos.md)). Renúncia do último admin congela a governança; o deploy externo deve usar multisig.
- **Digital Twin:** dados sintéticos; no cenário central a tarifa que maximiza só a margem da instituição elimina o P2P (resultado registrado, não forçado). A animação da tela usa uma réplica simplificada em TypeScript; os números oficiais vêm do experimento em Python.
- **Mercado:** só aceita moedas com o bytecode exato de `TokenizedCurrency` desta compilação; com tarifa positiva, brutos abaixo de 50 centavos não negociam (teto efetivo de 2%).
- **UX:** teste com voluntários (SPEC 8) ainda não feito; o [protocolo](docs/validacao-usabilidade.md) está pronto.
- **Viabilidade:** no cenário central sintético, a tarifa de 200 bps recupera R$ 494 dos R$ 2.649 de margem deslocada por ciclo. O P2P só empata com cerca de 90 clientes novos por ciclo ([análise](research/analise-viabilidade-final.md)). A comparação de negociação com LLM está pendente por falta de créditos aprovados.

## Uso de IA

Ver [`docs/uso-de-ia.md`](docs/uso-de-ia.md).

## Licenças

Código do projeto: [MIT](LICENSE). Dependências principais: OpenZeppelin Contracts (MIT), forge-std (MIT/Apache-2.0), Hardhat (MIT), viem (MIT), Next.js (MIT), React (MIT), FastAPI (MIT), NumPy/SciPy (BSD), z3-solver (MIT). O certora-cli é ferramenta externa, não distribuída no repositório.
