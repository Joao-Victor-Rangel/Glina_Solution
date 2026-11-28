# Glina Nexus — Verifiable Financial Space

**Proposta científica, empresarial e especificação técnica para o Hacklab Glina 2026 — Desafio 9**  
Versão 1.0 | 27/11/2026 | Documento de planejamento, não relatório de resultados.

## 1. Resumo executivo

O Glina Nexus propõe uma infraestrutura de ativos tokenizados em que as operações financeiras são transições de um sistema dinâmico discreto. A ideia central do autor é construir um espaço de transações restrito por identidades criptográficas e regras matemáticas, de maneira que operações autorizadas preservem propriedades de segurança especificadas. A blockchain executa as regras; um motor econômico propõe negociações; agentes de IA auxiliam sem controlar a autorização; verificadores independentes produzem evidências de segurança.

O produto terá dois domínios distintos: cotas de investimento com transferência regulada e mercado secundário de moedas fictícias USD, EUR e GBP. O objetivo empresarial é reduzir fricção operacional, melhorar a liquidez e criar uma política de tarifas que preserve incentivos para compradores, vendedores e a instituição. Não haverá dinheiro real, dados pessoais reais nem oferta de investimento.

## 2. Hackathon: contexto e objetivo

O [Hacklab Glina](https://www.hacklabglina.com/) é uma competição online de soluções digitais para finanças internacionais. O [catálogo v3, páginas 25–27](https://www.hacklabglina.com/assets/docs/desafios-v3.pdf) descreve o desafio escolhido. A competição começa em 28/11 às 9h e encerra em 04/12 às 23h59 (Brasília); a meta interna é finalizar em 03/12. A premiação geral é R$ 15 mil para a equipe vencedora, não por desafio. A entrega é pública, com demonstração navegável, repositório, README, evidências e vídeo de até três minutos.

A página oficial consultada em 27/11 informa cinco critérios de 0 a 20: impacto, criatividade, validação, relevância e apresentação. Também informa bônus de 10 pontos pelo check-in de pelo menos um integrante na abertura online de 27/11 às 19h. Confirmar com a organização se o check-in foi registrado; não presumir que o bônus foi obtido. Consultar edital vigente para elegibilidade, licenças e eventual reutilização de código anterior. Documentar o uso de IA.

### 2.1 Problema de negócio

Uma cota representa participação em uma estrutura de investimento fictícia, não uma moeda. Em um ativo regulado, a existência de saldo e assinatura válida não basta para permitir movimentação. As políticas precisam ser aplicadas de forma consistente mesmo quando o usuário não passa pela interface oficial. O usuário também deve entender uma rejeição e saber o que fazer.

Separadamente, clientes que possuem moeda estrangeira tokenizada podem desejar negociá-la com outros clientes, em vez de comprar ou resgatar pela instituição. Essa alternativa pode gerar liquidez e reduzir custos, mas também pode canibalizar a receita do mercado primário. A solução precisa estudar esse efeito, e não apenas criar um livro de ofertas.

### 2.2 Matriz de escopo e aceite

A tabela sintetiza o catálogo e transforma seus objetivos em entregas propostas; não é uma transcrição do edital.

| ID | Entrega | Evidência de aceite |
|---|---|---|
| R01 | Compliance no próprio ativo, quatro políticas no mínimo | Testes positivos e negativos por política |
| R02 | Transferência direta autorizada | Hashes de sucesso e falha em testnet |
| R03 | Mercado cambial fictício com oferta, proposta, aceite e histórico | Fluxo completo entre duas carteiras |
| R04 | Formação de preço transparente | Memória de cálculo com spread, penalidade e deságio |
| R05 | Explicações em português e privacidade | Interface com motivo e ação; inspeção dos dados on-chain |
| R06 | Testes automatizados, fuzzing e invariantes | Relatórios reproduzíveis |
| R07 | Administração parametrizável e segura | Gestor altera política; usuário comum não consegue |
| R08 | Eficiência de gas | Relatório comparativo por operação |
| R09 | Simulação econômica e análise de novos clientes | Comparação de cenários e sensibilidade |
| R10 | Lastro simulado, atestações e bloqueio de emissão | Falha de emissão após déficit ou atestação vencida |
| R11 | Entrega pública e documentação | Link, README, licenças, limitações, vídeo |

R01–R06 são o núcleo funcional; R07–R10 cobrem extensões avançadas descritas pelo catálogo. Verificação formal com SMT, agentes e provas de conhecimento zero são diferenciais propostos, não exigências de ferramentas específicas.

## 3. Ideia científica: espaço tokenizado não violável

A hipótese original é que a informação e a capacidade de agir podem ser delimitadas por identidades e regras criptográficas em um ambiente blockchain. A formulação rigorosa não exige um anel ou espaço de Hilbert: um sistema de transição de estados é suficiente e mais diretamente verificável. O espaço não é fechado no sentido de isolamento absoluto da internet; é fechado relativamente às transições autorizadas e às propriedades escolhidas.

### 3.1 Modelo formal

Defina um sistema $M=(S,A,F,I)$, onde S é o conjunto de estados possíveis, A as ações, F a função de transição e I o conjunto de invariantes. O estado inclui saldos por ativo e carteira, emissão total, credenciais de autorização, parâmetros e versões de políticas, prazos de desbloqueio, ordens, nonces, reservas atestadas e estado operacional.

$$\Omega=\{s\in S:\bigwedge_i I_i(s)\}$$

Uma ação a é habilitada quando a guarda G(s,a) é verdadeira. A propriedade de preservação é:

$$\forall s\in\Omega,\ \forall a\in A:\ G(s,a)\Rightarrow F(s,a)\in\Omega.$$

Prova por indução: verificar que o estado inicial pertence a Omega; demonstrar que cada transição habilitada preserva as invariantes. Por indução, qualquer sequência finita dessas transições permanece em Omega. Uma operação revertida não modifica o estado financeiro do contrato (embora possa gastar gas e alterar o nonce da conta externa). Esta é uma propriedade de segurança, não uma demonstração de disponibilidade ou ausência de todos os bugs.

### 3.2 Separar invariantes de guardas dependentes do tempo

Uma credencial pode expirar com o relógio, um investidor pode ser revogado enquanto possui saldo, e um custodiante pode informar déficit. Portanto, seria incorreto exigir que todo titular de saldo esteja sempre autorizado ou que a cobertura externa nunca diminua. Modelar esses acontecimentos como transições ambientais; manter um modo NORMAL e um modo RESTRITO. No modo restrito, novas emissões ficam bloqueadas e operações permitidas seguem política explícita. A condição de emissão é verificada a cada execução, inclusive se a atestação venceu sem transação prévia.

### 3.3 Propriedades a especificar

| Propriedade | Formulação / interpretação |
|---|---|
| Conservação | Soma dos saldos de cada ativo igual à sua emissão líquida; transferências não alteram supply |
| Autorização | Toda transferência comum bem-sucedida possui remetente e destinatário elegíveis naquele instante |
| Carência | A quantidade transferida não excede o saldo desbloqueado |
| Concentração | A posição agregada após compra não ultrapassa o teto definido; emissão, queima e alteração de teto tratadas explicitamente |
| Jurisdição | Ambas as partes atendem à elegibilidade do ativo e à política vigente |
| Lastro | Cada emissão bem-sucedida preserva cobertura mínima sobre a reserva atestada válida |
| Atomicidade | Pagamento e entrega ocorrem juntos ou não ocorrem |
| Replay | Cada ordem assinada é consumida no máximo uma vez, respeitando fills e cancelamentos |
| Governança | Só papéis autorizados alteram política ou reservas, com limites e registro |
| Privacidade | Nenhum documento, nome ou identificador civil entra em storage, calldata ou eventos |

A concentração por pessoa exige agregação de carteiras. Para o MVP, usar uma carteira ativa por investidor fictício, com vínculo off-chain e migração controlada, ou compromisso opaco de identidade cuidadosamente avaliado. Não alegar que limitar endereço equivale automaticamente a limitar pessoa. Usar teto absoluto no MVP ou denominador fixo da série; se usar percentual do supply variável, testar também queimas que reduzam o denominador. Revogação não deve confiscar saldo automaticamente.

### 3.4 Perguntas e hipóteses de pesquisa

- H1: guardas centralizadas no ativo preservam as invariantes sob todos os caminhos de execução modelados.
- H2: uma política de negociação otimizada aumenta a utilidade dos usuários sem reduzir a margem esperada da instituição em cenários definidos.
- H3: um agente que só propõe operações e consulta o motor determinístico não consegue, por sua atuação normal, autorizar uma operação que a blockchain rejeitaria.

H1 é avaliada por provas condicionais e testes; H2 por experimentos e análise de sensibilidade, sem garantia universal; H3 depende de isolamento de papéis e ausência de chaves privilegiadas no agente. A contribuição é a integração dessas abordagens em um protótipo específico, não reivindicar descoberta inédita de invariância, blockchain ou assinaturas digitais sem revisão bibliográfica.

## 4. Arquitetura do produto

```mermaid
flowchart TD
 U[Investidor / Gestor / Auditor] --> W[Next.js + Viem]
 W --> API[FastAPI + PostgreSQL]
 API --> E[Motor econômico e Digital Twin]
 API --> L[Agente de IA sem autoridade financeira]
 W --> C[Contratos em Sepolia]
 API --> C
 O[Custodiante fictício e atestador] --> C
 C --> IDX[Indexador de eventos]
 IDX --> API
 V[Foundry / Certora / Z3] --> C
```

A blockchain é a fonte de verdade de saldo, elegibilidade executável, ordens liquidadas e versões de política. PostgreSQL armazena cache, projeções e cenários sintéticos; não autoriza operações. O indexador trata confirmação, duplicação e reorganização de blocos. O frontend consulta pré-validação para UX, mas a operação é revalidada no momento da execução. O usuário assina com carteira de teste; backend e IA não guardam chaves dos investidores.

### 4.1 Contratos propostos

| Módulo | Responsabilidade |
|---|---|
| IdentityRegistry | Elegibilidade por ativo, autorização e revogação de endereços; sem dados pessoais |
| PolicyRegistry | Parâmetros limitados, versão, ativação e papéis administrativos |
| ComplianceEngine | Guardas determinísticas e códigos de rejeição |
| RestrictedShare | Cotas fictícias com bloqueio em todos os caminhos de movimentação |
| TokenizedCurrency | Tokens de USD, EUR, GBP com controle de emissão e transferência |
| SecondaryMarket | Oferta, proposta, aceite, cancelamento, prazo, histórico por eventos |
| Settlement | Troca atômica entre moeda e BRL de teste, tarifa e controle de fills |
| ReserveOracle | Reservas por moeda, assinaturas, sequência e validade |

Simplificar módulos se o prazo exigir: a liquidação pode morar no próprio mercado. Preferir contratos sem proxy no MVP, políticas configuráveis por papéis com ativação atrasada quando apropriada; evitar upgrade arbitrário que contorne regras. Usar OpenZeppelin e ERC-3643 como referências, sem alegar conformidade integral com ERC-3643 antes de testar a interface e os requisitos completos.

### 4.2 Fluxo de transferência

1. Consultar `canTransfer(from,to,asset,amount)` com motivo estruturado.
2. Mostrar saldo, elegibilidade, carência, concentração e explicação.
3. Usuário assina transação na carteira de teste.
4. O contrato do ativo reavalia todas as regras em um ponto comum de movimentação, inclusive `transferFrom` e a liquidação do mercado.
5. Se autorizada, alterar saldos e emitir evento. Caso contrário, reverter com erro customizado.
6. Registrar hash e link para explorador. Uma rejeição em `eth_call` não gera hash; para evidência de falha minerada, enviar uma transação de teste deliberadamente inválida com gas definido, em ambiente controlado, sem fundos reais. Eventos emitidos antes de revert não persistem.

Exemplos de erros: `WalletNotApproved`, `LockupActive`, `ConcentrationExceeded`, `JurisdictionDenied`, `ReserveStale`, `InsufficientCoverage`. A interface mapeia códigos para português com ação sugerida, sem expor informações privadas de terceiros.

### 4.3 Fluxo de mercado secundário

O vendedor publica uma oferta de 30 EUR fictícios. Um comprador propõe um preço em BRL fictício. O vendedor aceita; o contrato revalida partes, saldo, allowance, prazo, versão da política, nonce e tarifa máxima. Liquida os dois lados atomicamente e emite recibo. No MVP, aceitar apenas preenchimento integral para reduzir riscos; extensões podem suportar fills parciais com contabilidade rigorosa. Histórico mostra ofertas abertas, canceladas, expiradas e executadas. Proteger contra reentrância, ordem repetida, alterações de preço entre proposta e aceite, frontrunning relevante e rounding. Não usar escrow que crie uma exceção indiscriminada às restrições; liquidação direta por allowance e revalidação é suficiente.

### 4.4 Identidade e criptografia

ECDSA/EIP-712 para assinatura estruturada de ordens; domínio inclui chainId e contrato verificador. Assinar ativo, quantidade, preço, contraparte quando aplicável, nonce, expiração e versão da política. Usar bibliotecas auditadas, não implementar primitivas próprias. Assinatura comprova controle da chave, não identidade civil nem se a ação partiu de humano ou IA. O registro de identidade associa autorização de uma carteira a uma verificação fictícia off-chain; publicar somente sinal de elegibilidade, sem nome, documento, país ou hash de CPF. Uma credencial por ativo pode expressar elegibilidade de jurisdição sem expor o país. ZKP é uma extensão opcional para provar atributos e não é necessária para o MVP; considerar revogação, vínculo ao endereço, circuitos e setup. Blockchain é pública, não garante confidencialidade de saldos ou metadados.

## 5. Prova de lastro e controle de emissão

Para cada moeda c, R_c é a reserva atestada na mesma unidade do passivo L_c. Defina cobertura mínima k_c (por exemplo, 1). Uma emissão q exige:

$$R_c\geq k_c(L_c+q).$$

A atestação precisa estar dentro da validade, assinada por papel autorizado e associada à moeda, cadeia, contrato e número de sequência. Usar aritmética inteira e comparação por multiplicação com escala documentada. Não misturar dólares e euros sem conversão e política explícita. Exemplo: R=100.000 USD, L=95.000 USD; emissão de 5.000 pode ser permitida com k=1, mas 5.001 não. Se R cai a 90.000, bloquear novas emissões; não rejeitar a atualização do custodiante para manter uma falsa aparência de solvência. O sistema deve retornar ao normal apenas com cobertura e validade suficientes e política de reativação definida.

O custodiante é simulado: assinatura comprova origem da atestação, não existência do dinheiro externo. Um serviço consulta posição fictícia, compara supply e reserva, publica atestação e registra incidentes. A proteção de emissão é aplicada pelo contrato mesmo se o serviço de monitoramento estiver offline. Não prometer garantia de resgate real.

## 6. Modelo econômico e pesquisa operacional

### 6.1 Alternativas de negociação

Seja Q a quantidade de moeda, x a cotação de referência BRL/moeda, s_b e s_v os spreads de compra e recompra, e delta uma penalidade fictícia de saída antecipada. Defina custo de compra direta B=Qx(1+s_b), e valor líquido de resgate V=Qx(1-s_v)(1-delta). Para preço P por unidade e taxa total F em reais cobrada do comprador, as vantagens imediatas são:

$$u_b=B-QP-F,\qquad u_v=QP-V.$$

A margem incremental da instituição deve ser calculada contra o cenário sem P2P, incluindo tarifa, custos variáveis, margem primária perdida e receita incremental de novos clientes. Receita bruta de taxa não equivale a lucro incremental.

Exemplo inteiramente fictício: Q=100 EUR, x=6, compra direta a 6,20, recompra a 5,80, penalidade 5%; B=620, V=551. Se P=5,85 e F=5,85, o comprador paga 590,85 (economiza 29,15), o vendedor recebe 585 (ganha 34 acima do resgate) e a instituição recebe 5,85 brutos. As vantagens somam 69 reais antes de custos e contrafactual da instituição. Se a margem primária perdida exceder os benefícios incrementais, o P2P não é vantajoso para ela nesse cenário.

### 6.2 Câmbio futuro e deságio

Para uma obrigação futura hipotética em BRL de valor M_T, usar valor presente $M_T/(1+r)^{T}$, com r e T na mesma base temporal (por exemplo, taxa anual e T em anos). Para cotação futura estimada, definir cenário e risco de câmbio; não tratar uma previsão como preço garantido. Se modelar paridade coberta, usar $F_{0,T}=x(1+r_{BRL})^T/(1+r_{FX})^T$ sob hipóteses explícitas de ausência de arbitragem e taxas comparáveis. Separar deságio temporal, spread comercial e penalidade; evitar dupla contagem. Validar exemplos com planilha ou cálculo independente.

### 6.3 Barganha de Nash e matching

Definir utilidades U_i e alternativas d_i para comprador, vendedor e instituição. Maximizar produto ponderado dos excedentes positivos:

$$\max_{P,F}\prod_i(U_i-d_i)^{w_i},\quad U_i\geq d_i.$$

Usar soma ponderada de logs apenas quando excedentes são estritamente positivos. Se a região viável for vazia, não recomendar acordo; não esconder inviabilidade. O modelo simplificado é afim em P e F quando Q é fixo; nesse caso, pode ser resolvido com CVXPY quando a formulação satisfizer suas regras de convexidade. Para demanda não linear, otimização de SciPy ou busca em grade com validação de ótimo. Nashpy é opcional para jogos discretos; não é necessário para resolver barganha contínua. Comparar com preço médio e tarifa fixa.

Para múltiplas ofertas, construir grafo bipartido de compradores e vendedores elegíveis. Variáveis de fluxo q_ij representam quantidades casadas; limites de saldo, demanda, concentração e compatibilidade de preço são restrições. Maximizar excedente ou volume com custo. Usar programação linear para fluxo divisível ou inteira para lotes indivisíveis. Resultados são sugestões off-chain, sujeitas à revalidação on-chain. Uma IA não substitui o solver.

### 6.4 Digital Twin

Simular investidores heterogêneos, chegadas, demanda de câmbio, horizonte, penalidades, volatilidade, preferências de preço e liquidez. Incluir novos clientes que entram pelo primário, clientes que negociam P2P e clientes que saem. Separar demanda nova de migração do canal primário. Comparar A: sem P2P; B: tarifa fixa; C: tarifa otimizada. Usar sementes comuns para comparações pareadas, variação de parâmetros e cenários de estresse. Publicar configuração, código, CSV bruto, gráficos e intervalos de incerteza. Métricas: margem líquida, receita primária, novos clientes, volume, taxa de preenchimento, tempo de espera, spread efetivo, benefício por participante e concentração. Não forçar a conclusão de que C vence: resultados negativos também orientam política. Sem dados reais, os resultados são condicionais ao modelo sintético.

## 7. Agentes inteligentes dentro do espaço admissível

Um agente recebe objetivo, por exemplo vender 500 EUR por pelo menos 2.950 BRL líquidos. Consulta ofertas, busca soluções com o motor matemático, verifica elegibilidade em modo leitura, produz proposta explicada e aguarda assinatura. Um agente de compliance lê códigos de erro e políticas versionadas, explica sem inventar regras. Um agente de gestão pode sugerir alterações, mas não ativá-las. Ferramentas de escrita e chaves administrativas não ficam disponíveis à IA. Proteger contra prompt injection em descrições de ofertas e documentos; saída estruturada validada por esquema; não confiar em texto como autorização.

$$a^*=\arg\max_{a\in A_{admissível}(s)}U(a).$$

A admissibilidade calculada off-chain é apenas previsão; mudanças de estado podem invalidá-la. O contrato decide no instante da execução. Se API de IA falhar, o produto continua operando com interface e explicações determinísticas. GraphRAG e múltiplos agentes no produto são opcionais. O OpenClaw é ferramenta externa de desenvolvimento, não dependência operacional da solução.

## 8. Experiência do usuário e telas

- **Carteira:** saldos de cotas e moedas claramente separados, elegibilidade, prazos, transferir, recibos.
- **Mercado:** ofertas EUR/USD/GBP, preço de referência, proposta, aceite, custo total e benefício comparativo.
- **Compliance:** gestor muda limites e regras predefinidas, visualiza impacto, versão e autorização; não edita Solidity pela interface.
- **Lastro:** posição atestada por moeda, horário, cobertura, estado de emissão e histórico de incidentes.
- **Digital Twin:** cenários A/B/C, parâmetros, margem, liquidez e sensibilidade; distinguir simulação de dados da testnet.
- **Auditoria:** endereços dos contratos, hashes, políticas, resultados de testes, relatórios e limitações.

Critério de UX: um novo usuário consegue fazer uma negociação fictícia e entender uma rejeição sem assistência. Testar com 3–5 voluntários, se viável, sem coletar dados sensíveis; registrar tempo, sucesso, compreensão e melhorias reais.

## 9. Infraestrutura e organização de código

Stack escolhida como proposta, não exigência oficial: Solidity/OpenZeppelin/Foundry; Sepolia/Alchemy; Next.js/TypeScript/Viem; Python/FastAPI/NumPy/SciPy/CVXPY; PostgreSQL; Certora e Z3; GitHub Actions. Hospedar frontend em Vercel (plano elegível), API e banco em Railway. Simulações pesadas e fuzzing local; Certora usa serviço remoto conforme cota. OpenAI API opcional para o agente. Não há necessidade de GPU cloud. Começar com orçamento reservado de R$ 250 conforme planejamento anterior, sem presumir preços ou consumo atuais.

```text
glina-nexus/
  apps/web/                 # UI e integração de carteira
  apps/api/                 # API, projeções, agentes e simulação
  contracts/src/            # contratos e interfaces
  contracts/test/           # testes unitários, fuzz, invariantes
  contracts/script/         # deploy e cenários testnet
  economics/                # pricing, matching, digital twin
  verification/certora/     # especificações e resultados CVL
  verification/z3/          # modelo abstrato independente
  fixtures/                 # identidades e reservas fictícias
  research/                 # hipóteses, metodologia, resultados
  docs/                     # arquitetura, requisitos, threat model
  .github/workflows/        # CI/CD
```

Endpoints sugeridos: `GET /markets`, `GET /offers`, `POST /quote`, `POST /simulation`, `GET /simulation/{id}`, `GET /reserves`, `GET /policies`, `POST /explain`. Nenhum endpoint de IA pode assinar em nome do usuário ou modificar políticas. Usar variáveis de ambiente, chaves de teste isoladas, secret scanning, permissões mínimas, logs sem segredos e builds reproduzíveis.

## 10. Validação científica e segurança

### 10.1 Modelo de ameaças

Considerar usuário malicioso, carteira comprometida, operador administrativo indevido, oracle desatualizado, concorrência de ordens, falha de RPC, reorganização e erro do agente. Testar apenas contratos próprios e ambientes autorizados. Não usar infraestrutura, credenciais ou código corporativo. O modelo de confiança inclui consenso da rede, bibliotecas, custódia/atestador e governança. A revogação de chave e rotação de papéis precisam ter procedimentos definidos.

### 10.2 Plano experimental

| Experimento | Método | Resultado a registrar |
|---|---|---|
| Quatro políticas | Testes positivos, negativos e fronteiras | Matriz de casos e códigos de erro |
| Caminhos alternativos | transfer, transferFrom, mint, burn, settlement e admin | Cobertura e falhas por caminho |
| Sequências de operações | Foundry invariant + fuzz com sementes | Número de execuções, contraexemplos |
| Segurança formal | Certora/CVL sobre contratos; Z3 no modelo | Propriedade, hipóteses, proven/failed/timeout |
| Assinaturas | Replay, expiração, domínio e alteração de parâmetros | Rejeições e consumo de nonce |
| Lastro | Déficit, atestação vencida e emissão concorrente | Bloqueio e reativação conforme política |
| Atomicidade | Falha na segunda perna e saldo insuficiente | Ausência de liquidação parcial |
| Governança | Papel indevido e redução de limites | Bloqueio ou tratamento de estado restrito |
| Economia | Cenários pareados e sensibilidade | Margem, utilidade, liquidez e novos clientes |
| Eficiência | forge test --gas-report e benchmarks | Gas por operação e baseline |
| Experiência | Observação de usuários | Sucesso, compreensão e melhorias |

Fuzzing amostra entradas; não prova universalidade. Z3 verifica o modelo abstrato, não automaticamente o bytecode; Certora verifica propriedades especificadas sob hipóteses e pode retornar timeout. Não declarar uma propriedade provada sem relatório correspondente. Documentar versões, commit, solver, parâmetros, sementes, condições iniciais e resultados. Metas opcionais: 10 invariantes especificadas, 100 testes relevantes, 100 mil chamadas de fuzz e 1.000 cenários econômicos, reduzindo volume se necessário para obter evidência de qualidade. Nunca apresentar metas como resultados.

### 10.3 CI/CD e critérios de integração

Em cada PR: build, lint, testes Python/TypeScript/Solidity, verificações rápidas e análise de segredos. Em execução manual/noturna: fuzz ampliado, verificação formal, simulações e relatório de gas. Antes do deploy: testes E2E e revisão humana. Branches isoladas para agentes; merge apenas após aprovação. Publicar relatórios vinculados ao commit. Não expor runner pessoal a PRs de terceiros.

## 11. Estratégia de execução até 03/12

| Data | Entrega prioritária | Gate de aceite |
|---|---|---|
| 28/11 | Especificação, tokens e quatro guardas | Transferência válida e inválida local |
| 29/11 | Mercado P2P e interface mínima | Oferta/proposta/aceite e atomicidade |
| 30/11 | Deploy de teste, fuzz, governança | Hashes e relatórios reproduzíveis |
| 01/12 | Lastro e modelo de preços | Bloqueio de emissão e exemplos validados |
| 02/12 | Digital Twin, UX e integração | Comparação econômica e fluxo completo |
| 03/12 | Correções, documentação, vídeo | Release congelada e demo verificável |
| 04/12 | Reserva e submissão oficial | Conferência de links e envio antes do prazo |

Se atrasar: cortar GraphRAG, ZKP, agentes múltiplos, matching avançado e animações, nesta ordem aproximada. Não cortar requisitos básicos, explicações, testnet ou testes. Priorizar provas formais das propriedades centrais depois do MVP; não gastar todo o prazo em uma única prova que não converge.

## 12. Estratégia de avaliação e pitch

| Critério oficial | Evidência proposta |
|---|---|
| Impacto | Redução de fricção e análise econômica, com limites do modelo |
| Criatividade | Espaço invariante aplicado à autorização e negociação |
| Validação | Testes, contraexemplos, prova formal, gas, cenários e UX |
| Relevância | Rastreabilidade de todos os requisitos do desafio 9 |
| Apresentação | Demo clara, números reais de experimentos e documentação |

Roteiro de 180 segundos: 0–25s problema; 25–65s transferência válida e tentativa proibida diretamente no contrato; 65–105s oferta e liquidação P2P com preço explicado; 105–140s déficit de lastro e bloqueio; 140–165s resultados de verificação e simulação; 165–180s proposta de valor e conclusão. Gravar uma demonstração estável com hashes reais da testnet; preparar alternativa local se RPC falhar. Não afirmar probabilidade de vitória sem dados dos concorrentes.

## 13. Instrução central para os agentes de desenvolvimento

Tratem este documento como especificação inicial, não como prova de que a solução existe. Criem uma matriz de tarefas vinculada a R01–R11, com critérios de aceite e dependências. Primeiro construam um fluxo mínimo completo. Mantenham uma decisão arquitetural por alteração de escopo. Claude e Codex devem alternar implementação e revisão adversarial, trabalhar em branches isoladas e produzir evidências independentes. Nenhum agente pode inventar testes aprovados, resultados econômicos ou provas formais. Em caso de divergência matemática, produzam contraexemplo, revisem hipóteses e submetam ao responsável humano. Operações financeiras, deploys, merges e alterações de credenciais exigem aprovação. Documentem uso de IA e código de terceiros.

## 14. Definição de pronto

- [ ] Fluxos de cotas e moedas claramente separados.
- [ ] Quatro guardas aplicadas no contrato, inclusive fora do frontend.
- [ ] Mercado com oferta, proposta, aceite, liquidação e histórico.
- [ ] Preço, spread, penalidade e deságio reproduzíveis.
- [ ] Evidência de sucesso e revert na testnet.
- [ ] Administração de políticas sem alteração de código.
- [ ] Lastro fictício atestado e emissão condicionada.
- [ ] Testes e invariantes com relatórios reais e limitações.
- [ ] Simulação comparativa com impacto no canal primário.
- [ ] Interface navegável com erros em português.
- [ ] README, licenças, documentação de IA e dados fictícios.
- [ ] Vídeo de até três minutos e submissão.

## 15. Referências e limitações

Fontes oficiais verificadas em 27/11/2026: [site do Hacklab](https://www.hacklabglina.com/), [catálogo v3, pp. 25–27](https://www.hacklabglina.com/assets/docs/desafios-v3.pdf). Consultar o edital na página oficial para condições jurídicas e regras de reutilização. Referências técnicas para implementação: [ERC-3643](https://eips.ethereum.org/EIPS/eip-3643), [EIP-712](https://eips.ethereum.org/EIPS/eip-712), [OpenZeppelin](https://docs.openzeppelin.com/contracts/), [Foundry](https://getfoundry.sh/), [Certora](https://docs.certora.com/), [Z3](https://github.com/Z3Prover/z3), [CVXPY](https://www.cvxpy.org/). Essas são referências de partida, não uma revisão bibliográfica exaustiva.

Decisões de arquitetura, nome, parâmetros, hipóteses, orçamento e cronograma interno são propostas para discussão. O documento não contém código implementado, auditoria concluída, resultados experimentais ou prova de novidade acadêmica. O sistema não é inviolável em sentido absoluto; as garantias dependem das propriedades verificadas, do modelo de ameaças e das hipóteses explicitadas. A viabilidade econômica real exige dados e validação externa posterior.
