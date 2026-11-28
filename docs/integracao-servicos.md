# Integração de serviços do Glina Nexus

O checkout contém os contratos, a API de consulta e o motor econômico. O ensaio padrão roda em processo, na chain ID 31337. A Sepolia tem chain ID 11155111 e exige confirmação explícita para leitura e aprovação por transação para escrita. Os resultados desta rodada estão no [registro de implementação](reviews/build-infra.md).

## Requisitos R01–R11

| ID | O que existe | O que falta para o aceite |
|---|---|---|
| R01 | `CompliantToken` aplica elegibilidade, jurisdição, carência e teto. `Policies.t.sol` cobre transferências diretas, delegadas e emissão. | Referenciar a suíte no pacote público e demonstrar as guardas na UI e na testnet. |
| R02 | Smoke local com credenciais fictícias, emissão e dois recibos minerados. | Deploy autorizado e dois hashes verificáveis em Sepolia, com os respectivos recibos. |
| R03 | `SecondaryMarket` e testes locais de oferta, proposta, aceite, liquidação atômica e eventos. | Interface com histórico por eventos e ensaio entre duas carteiras. O módulo desta rodada lista EUR e usa BRL como liquidação. Validar a expansão para USD e GBP conforme o escopo da SPEC. |
| R04 | `pricing.py`, `discount.py`, casos econômicos em pytest e memória do exemplo 6.1 em `POST /quote`. | Exibir a memória, o spread, a penalidade e o deságio na demonstração. |
| R05 | Catálogo em português, API determinística e inspeção de privacidade em `docs/privacidade-onchain.md`. | Integrar motivo e ação na UI e verificar o fluxo com usuários fictícios. |
| R06 | Suítes Solidity e Python, fuzzing, invariantes e configuração de execução ampliada. | Publicar os relatórios do commit de entrega com parâmetros, versões e limitações. Certora depende de acesso. |
| R07 | Políticas versionadas, testes de permissão e verificação pós-deploy dos papéis designados. | Demonstrar alteração pelo gestor e rejeição para usuário comum na instância de entrega. |
| R08 | Medição local com baseline ERC-20 e relatório em `docs/reports/gas.md`. | Regenerar e vincular o relatório ao commit de entrega. |
| R09 | Digital Twin com cenários A/B/C, sensibilidade, CSV e resultados sintéticos em `research/twin-resultados.md`. | Integrar a visualização e comunicar os limites do contrafactual e do cenário de novos clientes. |
| R10 | Oráculo ligado às moedas, testes de déficit e validade, restrição de emissão antes de atestação válida. | Na demonstração, publicar uma atestação fictícia autorizada e comprovar o bloqueio após déficit ou vencimento. |
| R11 | SPEC, matriz, licença, documentação técnica e logs de revisão. | Integrar README da entrega, créditos e uso de IA, publicar os links, gravar o vídeo e submeter. |

## Definição de pronto da SPEC 14

| Item | Evidência atual e pendência |
|---|---|
| Fluxos de cotas e moedas claramente separados | Contratos distintos no deploy local. Validar a separação de fluxos na UI da branch web. |
| Quatro guardas aplicadas no contrato | Cobertura local em `Policies.t.sol` e em invariantes. Reproduzir a rejeição direta na demo. |
| Oferta, proposta, aceite, liquidação e histórico | Contrato, eventos e testes locais. Integrar o histórico e ensaiar o fluxo de ponta a ponta. |
| Preço, spread, penalidade e deságio reproduzíveis | Motor, memória de cálculo e testes. Incluir exemplos reproduzíveis no material público. |
| Sucesso e revert na testnet | Os recibos locais estão no registro de implementação. Gerar evidências Sepolia após aprovação. |
| Administração de políticas sem alteração de código | `setPolicy`, versões e testes de papéis. Demonstrar a ação pelo gestor designado. |
| Lastro fictício e emissão condicionada | Testes de reserva; deploy liga o oráculo e começa sem atestação. Preparar a demonstração com dados sintéticos e aprovação do atestador. |
| Testes, invariantes, relatórios e limitações | Resultados locais e relatório de gas. Vincular os relatórios finais ao commit e descrever os limites de cobertura. |
| Simulação comparativa e impacto no primário | CSVs pareados e análise de sensibilidade. Exibir margens, clientes novos e hipóteses com dados sintéticos. |
| Interface navegável e erros em português | Catálogo e API existem. Integrar `apps/web` e exercitar a navegação. |
| README, licenças, IA e dados fictícios | Licença e documentação existem. Consolidar créditos, instruções e dados de demonstração no README. |
| Vídeo de até três minutos e submissão | Pendentes após validação integrada e aprovação humana da publicação. |

## Serviços e limites

| Serviço | Uso previsto | Orçamento e limites |
|---|---|---|
| Sepolia / MetaMask | Carteiras de teste assinam. Alchemy fornece RPC em 11155111. | Saldo informado de 1,465 SepoliaETH. Custo em SepoliaETH = gas utilizado × preço efetivo do gas. Para orçamento conservador por envio, usar limite de gas × taxa máxima. Saldo por carteira, preços de gas e limites de faucet dependem do momento. |
| Alchemy | RPC de deploy, pré-validação, leitura e recibos. | Plano gratuito informado. Verificar no painel unidades de computação, taxa de requisições, limites e consumo. |
| Etherscan | Exploração de recibos e verificação opcional de fontes. | Verificar no painel disponibilidade da API em Sepolia, cota e limite de taxa. |
| Railway | FastAPI via Docker, com PostgreSQL opcional para projeções quando implementadas. | Crédito informado de US$ 5. Verificar no painel o consumo de CPU, memória, tráfego, banco e armazenamento, as condições do crédito e o teto aplicável. |
| Vercel | Next.js em `apps/web` (Root Directory), configurado por `apps/web/vercel.json`, com deploy automático desligado. | Plano Hobby, gratuito e restrito a uso não comercial. Verificar no painel os limites de builds, tráfego e execução. |
| GitHub Actions | CI em push e PR, relatório agendado e preparação manual opcional. | US$ 5 adicionais informados. Verificar no painel minutos, armazenamento de artefatos, política de cobrança e disponibilidade de revisores obrigatórios. |
| Tenderly | Simulação prévia e análise de transações autorizadas. | Verificar no painel a disponibilidade em Sepolia, cotas de simulação e limite de uso. |
| OpenAI API | Reformulação opcional de textos do catálogo. | Crédito informado de US$ 10, com recarga desligada. Verificar no painel saldo, preço do modelo e limites. A configuração inicial mantém a integração desativada e o teto em US$ 0. |
| Certora | Verificação quando houver acesso, com resultados e hipóteses vinculados ao bytecode analisado. | Acesso pendente. Verificar no painel cota, tempo de execução e condições antes de enviar código. |

Sepolia é a fonte de verdade para saldos, elegibilidade, políticas e liquidação. O frontend consulta o contrato para pré-validar e usa a carteira do usuário para assinar. O contrato reexecuta as guardas. O FastAPI fornece `/health`, `/explain`, `/quote` e `/policies/catalogo`. Uma projeção futura em PostgreSQL precisará tratar duplicação, confirmações e reorganizações. Para o agente, uma eventual chamada à OpenAI receberá apenas o texto do catálogo e devolverá uma reformulação validada. Códigos, fatos e ação sugerida permanecem determinísticos. Desativação, indisponibilidade, resposta inválida ou teto de gasto atingido levam à resposta original. O agente fica sem chave, assinatura, alteração de políticas ou função de autorização.

## Segredos e configuração

| Onde | Variáveis e responsabilidade |
|---|---|
| Keystore local do Hardhat | `SEPOLIA_PRIVATE_KEY` para o deployer. `SEPOLIA_REGISTRAR_PRIVATE_KEY`, `SEPOLIA_ISSUER_PRIVATE_KEY` e `SEPOLIA_SMOKE_SENDER_PRIVATE_KEY` são chaves separadas para o ensaio. Use `npx hardhat keystore set NOME` no keystore de produção. Pode guardar `SEPOLIA_RPC_URL` e `ETHERSCAN_API_KEY` do mesmo modo. |
| Ambiente do operador | `CONFIRM_DEPLOY=yes` para comandos diretos confirmados; os scripts usam `--confirm-sepolia`. `GLINA_DEPLOY_PARAMETERS`, `GLINA_DEPLOYER_ADDRESS`, endereços `GLINA_*_ADDRESS` e três `SMOKE_*` identificam o ensaio. `SEPOLIA_CHAIN_ID` no exemplo serve de referência. |
| GitHub Actions / Secrets | A CI e o preflight usam o token efêmero padrão com `contents: read`. O environment protegido `sepolia` registra o aceite do preflight. Nenhum segredo próprio é requerido nesta configuração. |
| Railway | `PORT` (definida pela Railway), `CORS_ORIGINS` (vazia enquanto a web não chama a API), `RAILWAY_DOCKERFILE_PATH`. `DATABASE_URL` só será necessário quando existir persistência. A chave `OPENAI_API_KEY` seria secreta e exclusiva do servidor, com modelo, ativação e teto configurados após aprovação e implementação do limitador. |
| Vercel | Chain ID Sepolia, explorador aprovado e até oito endereços públicos do manifesto T1 (lista em `apps/web/README.md`). Sem endereços, a web roda em demonstração. Mantenha `NEXT_PUBLIC_API_URL` e `NEXT_PUBLIC_RPC_URL` vazias. A build valida a configuração pública antes de compilar. `node scripts/check-web-bundle.mjs` complementa essa validação na saída. |
| Tenderly | Conta e projeto identificam a simulação. `TENDERLY_ACCESS_KEY` fica no cofre do operador, somente se uma integração autorizada precisar dele. |

O [arquivo de referência](../.env.example) documenta as variáveis. Hardhat resolve `configVariable` via keystore ou ambiente conforme a variável. As chaves de assinatura Sepolia exigem keystore. Um `.env` local é ignorado pelo Git e os scripts não o carregam automaticamente. A configuração dos papéis é pública por natureza. Copie o [exemplo de parâmetros](../contracts/ignition/parameters/sepolia.example.json) para `contracts/ignition/parameters/sepolia.local.json` e preencha oito endereços distintos, todos diferentes do deployer. Os valores de política usam unidades de cotas ou centavos, máscara de grupos e segundos. A taxa e a cobertura usam pontos-base. O gestor controla as políticas dos tokens e as tarifas do mercado. O pausador recebe também o poder de listagem do contrato por meio de `MARKET_ADMIN_ROLE`. A administração raiz pode recompor os papéis. O deployer inicial abre mão dos papéis após configurar cada contrato.

## Fases e autorizações

1. **Ensaio local.** Revise o checkout e execute build, testes, deploy em processo, check, smoke e varredura. Valide as saídas e a alteração de chaves que seria necessária somente em fase externa. O preflight opcional é `workflow_dispatch` da branch padrão. Antes de acioná-lo, crie o environment `sepolia` com revisores obrigatórios, bloqueio de autoaprovação e restrição à branch de release. Se a proteção estiver indisponível no plano, use o ensaio local. O workflow produz um artefato local e o operador mantém a assinatura em seu terminal.
2. **Preparação externa autorizada.** Confirme os limites e custos no painel, aprove o gasto, a configuração e cada carteira fictícia. Aprove cada transação de abastecimento das carteiras de teste. Revise a configuração inicial, limites de gas, capacidade de retomada e separação dos papéis. Simule as operações no Tenderly conforme o acesso autorizado, preservando revisão dos parâmetros e resultados. A simulação local é o padrão antes de qualquer ação externa.
3. **Deploy Sepolia autorizado.** Em `contracts/`, depois de `npm run build`, use `node scripts/deploy-sepolia.ts --confirm-sepolia` no terminal interativo. Aprove o deploy e cada envio digitando `ENVIAR` após revisar o resumo da transação. Em caso de interrupção, confira os recibos e reexecute com o mesmo deployer, commit, parâmetros e journal em `ignition/deployments/chain-11155111/`. Registre os oito endereços (`GLINA_*_ADDRESS`, incluindo USD e GBP) e execute `node scripts/check-deploy.ts --confirm-sepolia` para leitura. Depois gere o manifesto com `node scripts/manifest.ts --confirm-sepolia --web` (somente leitura, sem transações; confira `source.dirty=false` e os endereços impressos antes de publicar a web): ele confere o deployment, grava `deployments/sepolia-manifest.json` (endereços, codehashes, papéis, parâmetros e commit) e `apps/web/src/data/deployment-t1.json`, o único manifesto que a build da web aceita para o modo on-chain. Se a publicação de fontes for aprovada, configure `CONFIRM_DEPLOY=yes` durante o comando `npx hardhat verify --network sepoliaRead ...` e informe os argumentos exatos do construtor a partir do journal e dos artefatos.
4. **Evidências autorizadas.** Configure as chaves e endereços do ensaio e execute `node scripts/smoke-sepolia.ts --confirm-sepolia`. Aprove individualmente as duas credenciais, a emissão e as duas transferências. Se houver carência, use primeiro `--stage=setup`, aguarde o desbloqueio e use `--stage=success` e `--stage=failure`. Em caso de interrupção após um envio, confira o hash impresso e o nonce antes de repetir. Se sobrar `sepolia-evidencias.json.lock` após uma queda, confirme o encerramento do processo antes de remover o arquivo de trava. Para o fluxo de mercado e lastro, coloque no keystore as chaves do atestador e de duas carteiras fictícias (`SEPOLIA_ATTESTOR_PRIVATE_KEY`, `SEPOLIA_DEMO_SELLER_PRIVATE_KEY`, `SEPOLIA_DEMO_BUYER_PRIVATE_KEY`, além das do registrador e do emissor), abasteça vendedor, comprador e atestador com SepoliaETH, defina `DEMO_SELLER` e `DEMO_BUYER` e execute `node scripts/demo-market.ts --confirm-sepolia --asset=EUR`. O script credencia as partes e a tesouraria, atesta o lastro, emite os saldos fictícios, publica a oferta, envia a proposta e aceita (exemplo do SPEC: 100,00 a 5,85, bruto 585,00, tarifa 5,85). Em seguida registra uma atestação em déficit, minera a emissão bloqueada e restaura a cobertura. A demonstração em Sepolia exige carência zero em BRL e no ativo e altera estado compartilhado: o lastro do ativo fica em déficit entre a segunda e a terceira atestação, e credenciais ausentes ou vencidas das partes e da tesouraria são emitidas (uma credencial vigente da tesouraria em grupo não aceito interrompe a execução, sem substituição). Cinco signatários precisam de SepoliaETH: registrador, emissor, atestador, vendedor e comprador. O script mostra o plano e pede `DEMONSTRAR`; antes de cada assinatura EIP-712 mostra os campos, o hash tipado e o efeito sobre o lastro e pede `ASSINAR`, porque a assinatura sozinha já permite que qualquer conta registre a atestação; cada envio pede `ENVIAR`. Os 15 envios previstos pressupõem o estado inicial do ensaio; credenciais ou saldos já existentes reduzem esse número. As evidências ficam em `deployments/sepolia-demo-mercado.json`, com o hash de cada envio gravado antes da espera pelo recibo, e uma trava `.lock` impede execuções simultâneas. Se a execução parar depois do déficit, rode `node scripts/demo-market.ts --confirm-sepolia --asset=<mesmo ativo> --stage=restore` para registrar a restauração. Arquive o JSON antes de uma nova execução completa.
5. **Hospedagem autorizada.** Na Railway, configure um serviço vazio com a fonte Git desconectada e publique manualmente o SHA autorizado. Se usar integração Git, confirme o bloqueio de deploy por push antes de conectar. Se o painel exigir a fonte primeiro, proteja previamente um branch dedicado de release contra alterações fora do fluxo de autorização por SHA e conecte somente esse branch, com autorização para o primeiro deploy. Sem essa proteção, mantenha a fonte desconectada. Use a raiz como contexto, `apps/api/Dockerfile` como Dockerfile e `/apps/api/railway.json` como configuração. A imagem copia fontes Python e Solidity e serve `/health` na porta atribuída. Deixe `CORS_ORIGINS` vazia enquanto a web estiver sem cliente da API. Quando houver um cliente, use origens na forma serializada pelo navegador, separadas por vírgula. Rode `node scripts/smoke-api.mjs <url>` localmente e após uma publicação autorizada. Na Vercel, confirme `apps/web` como Root Directory, a inclusão de arquivos externos e Node 24.x antes do primeiro build. Use as variáveis públicas aprovadas e confira o SHA de cada release manual. [Roteiro de infraestrutura pública T2](reports/t2-infra-publica.md)
6. **Entrega e serviços opcionais.** Revise os links, a documentação de IA, a licença e o vídeo. Aprove a submissão pública. Ative OpenAI somente após implementar e testar o limitador e autorizar o gasto. Ao liberar Certora, aprove envio e consumo de cota, e registre o resultado efetivo.

Para reproduzir o servidor local a partir de `apps/api/` com as dependências instaladas, use PowerShell.

```powershell
$env:PYTHONPATH = (Resolve-Path ../../economics).Path
$env:CORS_ORIGINS = 'http://localhost:3000'
.\.venv\Scripts\python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

## Operação da FIX-1

### Rotação do administrador raiz

1. Prepare o sucessor, de preferência uma multisig com signatários e quórum aprovados. Confirme a rede, os seis contratos, o endereço e a capacidade de a multisig autorizar uma chamada.
2. Com o root atual, conceda `DEFAULT_ADMIN_ROLE` ao sucessor em cada contrato. Após as confirmações, confira `hasRole`, `getRoleAdmin` e uma chamada administrativa de teste com o sucessor. Registre os recibos e quem validou cada contrato.
3. Só então revogue ou renuncie ao root anterior. Rode `check-deploy.ts` com a configuração esperada quando ainda se tratar do estado inicial do deploy. Em uma instalação já operada, confira a matriz de papéis e registre a diferença em relação ao estado inicial esperado pelo checker. A perda do último root exige uma recuperação por nova implantação e migração coordenada.

### Recuperação de carteira

Em incidente de chave, revogue a credencial antiga, preserve o registro do incidente e valide a identidade do titular por canal autorizado. Credencie uma carteira nova. Com aprovação da instituição, concilie o resgate administrativo do saldo antigo e uma eventual reemissão na carteira nova com o livro de custódia, as travas e as guardas de emissão. Os titulares devem emitir novas approvals. As gerações invalidam delegações ligadas à revogação, inclusive as feitas durante a quarentena se houver recredenciamento. Se só houve vencimento, a renovação mantém as delegações existentes. Uma chave comprometida continua fora de uso.

### Fotografia do atestador

1. Use uma reserva segregada por `(chainId, endereço do TokenizedCurrency)` em conta ou subconta exclusiva. Identifique a reserva e o passivo nesse mesmo par, inclusive quando dois contratos usam o mesmo código de moeda. Uma migração deve zerar a atribuição antiga antes de contar o mesmo saldo em outra reserva.
2. Combine o corte com o operador de resgates. Aguarde a finalidade dos resgates on-chain e a liquidação dos respectivos pagamentos no livro de custódia. Concilie todos os débitos incluídos no marcador antes da fotografia. Use a evidência do saldo já debitado e leia `totalRedeemed()` no bloco final correspondente ao corte. Se houver pagamento pendente ou divergência, adie essa fotografia e siga o procedimento de incidente. O saldo anterior continua sujeito ao desconto dos resgates posteriores ao seu marcador.
3. Registre rede, oráculo, endereço do token, bloco e horário do corte, sequência, saldo e unidade, `redeemedMark`, validade e evidências de conciliação. Escolha uma sequência admissível superior à última, use o domínio EIP-712 do deploy e assine com `ATTESTOR_ROLE`. Publique pelo relayer e verifique o recibo e a cobertura registrada.
4. Em déficit conciliado, publique a fotografia atualizada ainda que a cobertura esteja abaixo do mínimo. Em caso de saldo incerto ou chave comprometida, acione o root para encerrar a validade da fotografia e rotacionar o papel de atestador se aplicável. Invalide operacionalmente assinaturas pendentes da chave anterior e concilie uma fotografia nova antes de retomar emissão.

## Checklist de evidências da R02

- [ ] Vincular commit, chain ID 11155111, endereços do deploy, carteira remetente fictícia e parâmetros observados.
- [ ] Registrar `canTransfer=true` com código 0 antes da transferência que terá sucesso.
- [ ] Registrar o hash e o link do explorador da transação válida, com número do bloco, status, evento `Transfer` e saldos.
- [ ] Registrar `canTransfer=false` com código 3 para a carteira sem credencial. A consulta `eth_call` é só pré-validação.
- [ ] Aprovar a tentativa inválida com gas fixo, confirmar inclusão em bloco e registrar hash distinto, link do explorador, status revertido e ausência de logs e alteração de saldos/supply.
- [ ] Revisar as confirmações e salvar `contracts/deployments/sepolia-evidencias.json`. O ensaio local grava `local-evidencias.json` no mesmo diretório, para a chain ID 31337.
