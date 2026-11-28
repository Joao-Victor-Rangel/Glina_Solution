# Privacidade on-chain — R05

O inventário cobre os seis arquivos de `contracts/src/` e as bases ERC-20, AccessControl, EIP-712 e ReentrancyGuard referenciadas pelo projeto. Constantes e valores fixados na criação também aparecem no inventário. As estruturas usadas apenas durante uma chamada aparecem com a interface que as expõe.

Nenhum contrato modela campos de cadastro civil como nome de pessoa, CPF, documento, país de residência ou hash de CPF. Endereços identificam carteiras e contratos. Eles são pseudônimos e podem ser vinculados a pessoas por fontes externas. Nomes e símbolos ERC-20 são textos livres definidos no deploy e devem conter apenas rótulos dos ativos fictícios.

Um observador pode consultar funções de leitura, inspecionar armazenamento e código, e acompanhar entradas de transações, eventos e horários de blocos. A visibilidade Solidity `private` restringe o acesso pelo código de outros contratos. Os dados continuam legíveis externamente. Uma transação revertida não preserva alterações nem eventos, mas a entrada de uma transação minerada continua pública. Simulações e rastreamentos podem mostrar dados detalhados de falha.

## Bases herdadas

| Base e contratos que a usam | Estado | Exposição |
|---|---|---|
| ERC-20 em `CompliantToken`, `RestrictedShare` e `TokenizedCurrency` | `_balances`, `_allowances`, `_totalSupply`, `_name`, `_symbol` | Saldos por carteira, permissões por par titular–operador, total emitido e rótulos do ativo. Consultáveis por `balanceOf`, `allowance`, `totalSupply`, `name` e `symbol`. Permissões consumidas por `transferFrom` podem mudar sem um novo evento `Approval`. |
| AccessControl nas seis classes | `_roles` (cada `RoleData` contém `hasRole` e `adminRole`), `DEFAULT_ADMIN_ROLE` | Associação de endereços a funções administrativas, relação entre funções e identificador da função raiz. `hasRole` e `getRoleAdmin` respondem consultas específicas. O histórico de eventos permite reconstruir atribuições. |
| EIP-712 em `ReserveOracle` | `TYPE_HASH`, `_cachedDomainSeparator`, `_cachedChainId`, `_cachedThis`, `_hashedName`, `_hashedVersion`, `_name`, `_version`, `_nameFallback`, `_versionFallback` | Dados públicos do domínio de assinatura. O nome fixo é “Glina ReserveOracle” e a versão é “1”. Os campos de armazenamento para textos que não cabem no formato curto ficam vazios neste contrato. `eip712Domain` e `domainSeparator` expõem dados do domínio. |
| ReentrancyGuard em `SecondaryMarket` | Entrada de armazenamento `REENTRANCY_GUARD_STORAGE`, estados `NOT_ENTERED` e `ENTERED` | Marca interna que evita a reentrada em operações protegidas. Sem registros de usuários. |

| Evento herdado | Exposição |
|---|---|
| `Transfer(from, to, value)` | Endereços e quantidade. Uma ponta nula sinaliza emissão ou queima. |
| `Approval(owner, spender, value)` | Endereços do titular e do operador e valor autorizado. |
| `RoleAdminChanged(role, previousAdminRole, newAdminRole)` | Função e identificadores das funções administradoras anterior e nova. |
| `RoleGranted(role, account, sender)` | Função, conta que a recebeu e conta que concedeu. |
| `RoleRevoked(role, account, sender)` | Função, conta que a perdeu e conta que executou a remoção. |
| `EIP712DomainChanged()` | Evento declarado pela interface herdada de EIP-712, sem campos. O oráculo usa domínio fixado no deploy e não emite esse evento. |

## IdentityRegistry.sol

| Estado | Exposição |
|---|---|
| `REGISTRAR_ROLE`, `MAX_VALIDITY` | Identificador da função que emite e revoga credenciais e validade máxima de 730 dias. |
| `_credentials[wallet]` | Endereço como chave. `expiresAt` registra a data de vencimento, `eligibilityGroup` é o código numérico do grupo e `active` indica se o registro está ativo. `credentialOf` retorna a verificação vigente, o grupo e a data. `isVerified` combina a marca ativa com o horário atual. `eligibilityGroupOf` retorna o grupo armazenado. |

| Evento | Exposição |
|---|---|
| `CredentialIssued(wallet, eligibilityGroup, expiresAt)` | Carteira, grupo e vencimento de uma emissão ou renovação. |
| `CredentialRevoked(wallet)` | Carteira revogada e, pelo bloco, momento da revogação. Os registros históricos continuam acessíveis. |

O grupo representa um critério de elegibilidade, com significado definido fora da rede. O grupo, a validade e o ciclo da credencial são públicos. A combinação do grupo com as regras aceitas por cada ativo pode indicar restrições de uma carteira. Um observador que conheça a tabela dos grupos ou que cruze transações, horários e registros de terceiros pode inferir atributos adicionais.

## CompliantToken.sol

| Estado | Exposição |
|---|---|
| `POLICY_ADMIN_ROLE`, `ISSUER_ROLE`, `REDEEMER_ROLE`, `PAUSER_ROLE`, `MAX_LOCKUP` | Identificadores das funções de política, emissão, resgate e pausa e carência máxima de 730 dias. |
| `identity`, `_decimals` | Endereço do registro de elegibilidade imutável e escala de unidades do ativo, retornada por `decimals`. |
| `_policy` | `maxBalance` é o teto de saldo por carteira, `allowedGroups` indica quais grupos o ativo aceita e `lockupSeconds` indica a duração da carência de emissão. Disponíveis por `policy`. |
| `policyVersion`, `paused` | Versão da política e estado de pausa. |
| `_locks[holder]` | Por carteira, `amount` registra a quantidade travada e `until` registra o instante de liberação. `lockOf` retorna os dados registrados. `lockedBalanceOf` e `unlockedBalanceOf` mostram o efeito atual da trava. |

| Evento | Exposição |
|---|---|
| `PolicyUpdated(version, maxBalance, allowedGroups, lockupSeconds)` | Versão, teto, grupos aceitos e duração da carência. |
| `Paused(by)`, `Unpaused(by)` | Mudança de disponibilidade e endereço do operador. |
| `Issued(to, amount, lockedUntil)` | Carteira que recebeu a emissão, quantidade e data de carência informada para a emissão. |
| `Redeemed(from, amount, operator)` | Carteiras do titular e do operador e quantidade resgatada. |

A partir dos saldos, travas, permissões e regras, um observador pode estimar a possibilidade de envio e o espaço para recebimento. As funções de pré-validação aceitam endereços fornecidos pelo chamador, inclusive os de outras carteiras, e devolvem um motivo estruturado. Dados de falha em chamadas simuladas também podem conter endereços ou quantidades.

## RestrictedShare.sol

A cota usa todo o inventário de `CompliantToken` e suas bases. O construtor fixa zero casas decimais e recebe nome do ativo, símbolo, registro de elegibilidade, carteira administradora e política inicial. A classe não declara estado ou eventos adicionais. É possível associar a uma carteira posições em cotas, datas de liberação e histórico de movimentação.

## TokenizedCurrency.sol

Além do inventário de `CompliantToken` e suas bases, a moeda usa duas casas decimais e declara os itens abaixo.

| Estado | Exposição |
|---|---|
| `currencyCode` | Código de três caracteres da moeda usado para identificar o ativo. Coincide com a denominação da moeda, sem informar a jurisdição da carteira. |
| `COVERAGE_SCALE`, `MIN_COVERAGE_BPS`, `MAX_COVERAGE_BPS` | Escala da regra de cobertura e limites de 100% a 300%. |
| `reserveOracle`, `minCoverageBps`, `totalRedeemed` | Endereço do oráculo configurado, cobertura exigida e volume acumulado de resgates do ativo. |

| Evento | Exposição |
|---|---|
| `ReserveOracleUpdated(previous, current)` | Endereços anterior e atual do oráculo. |
| `MinCoverageUpdated(previousBps, currentBps)` | Exigências de cobertura anterior e atual. |

`reserveStatus` também expõe se há oráculo configurado, validade e sequência da comprovação, reserva efetiva, passivo, cobertura exigida, suficiência e espaço para novas emissões. É possível acompanhar interrupções de emissão e estimar sua capacidade. As reservas são agregadas por contrato de ativo. O oráculo não recebe extratos nem identifica clientes do custodiante.

## ReserveOracle.sol

| Estado | Exposição |
|---|---|
| `ATTESTOR_ROLE`, `MAX_VALIDITY`, `MAX_SEQUENCE_GAP`, `ATTESTATION_TYPEHASH` | Função que pode assinar, prazo máximo de sete dias, salto máximo de 1.000 na numeração e identificador do formato assinado. |
| `_records[token]` | Por ativo, `reserve` é a reserva declarada, `redeemedMark` é o total resgatado no instante de referência, `sequence` é a numeração, `issuedAt` e `validUntil` são horários e `deficit` indica incidente registrado. `reserveOf` retorna o registro. `coverageOf` deriva validade e cobertura atuais, reserva efetiva, passivo, porcentagem mínima e valor exigido. |

| Evento | Exposição |
|---|---|
| `AttestationRecorded(token, sequence, attestor, reserve, redeemedMark, issuedAt, validUntil, relayer)` | Endereço e numeração do ativo atestado, carteiras de quem assinou e de quem transmitiu, valores agregados e horários. |
| `ReserveDeficit(token, sequence, effectiveReserve, required, supply)` | Ativo, comprovação, reserva efetiva, exigência e passivo de um déficit registrado. |
| `ReserveRestored(token, sequence, effectiveReserve, required)` | Ativo, comprovação e valores que encerraram um incidente. |
| `AttestationRevoked(token, sequence, by)` | Ativo, comprovação e carteira que revogou a validade. |

A entrada de `submit` torna públicos os campos da estrutura `Attestation` e a assinatura. A assinatura permite ligar o registro à carteira autorizada e não comprova a existência da reserva fora da rede. O histórico revela horários de publicação, trocas operacionais e períodos de déficit. `IReserveBacked` é só uma interface. `CoverageMath` registra apenas a constante `BPS` de escala e não mantém armazenamento mutável nem declara eventos.

## SecondaryMarket.sol

| Estado | Exposição |
|---|---|
| `FEE_ADMIN_ROLE`, `MARKET_ADMIN_ROLE`, `MAX_FEE_BPS`, `BPS`, `MAX_TTL`, `PAYMENT_CODE` | Identificadores das funções administrativas, teto de tarifa de 2%, escala da tarifa, prazo máximo de 90 dias e código BRL. |
| `paymentToken`, `feeBps`, `feeRecipient`, `paused` | Endereço da moeda de pagamento, tarifa vigente, carteira que recebe a tarifa e estado de pausa. |
| `offerCount`, `proposalCount`, `isListed[asset]` | Contadores de ofertas e propostas e situação de listagem por endereço de ativo. |
| `_offers[offerId]` | `seller`, `expiry`, `status`, `asset`, `quantity` e `askPrice`. Expõe carteira vendedora, prazo, situação registrada, ativo, quantidade e preço mínimo. |
| `_proposals[proposalId]` | `buyer`, `expiry`, `status`, `offerId`, `price`, `maxFee`, `feeRecipient`, `assetPolicyVersion` e `paymentPolicyVersion`. Expõe carteira compradora, prazo, situação registrada, oferta vinculada, preço e tarifa máxima propostos, carteira que receberia a tarifa e versões de política registradas na proposta. |

| Evento | Exposição |
|---|---|
| `OfferPosted(offerId, seller, asset, quantity, askPrice, expiry, offerHash)` | Identificadores da oferta, vendedor e ativo, quantidade, preço mínimo, prazo e resumo criptográfico dos termos. |
| `OfferCancelled(offerId, seller)` | Oferta cancelada e carteira vendedora. |
| `ProposalSubmitted(proposalId, offerId, buyer, price, maxFee, expiry, gross, feeRecipient, termsHash)` | Proposta vinculada à oferta, carteira compradora, preço, tarifa máxima, prazo, valor principal, carteira de tarifa e resumo dos termos. |
| `ProposalCancelled(proposalId, buyer)` | Proposta cancelada e carteira compradora. |
| `Settled(offerId, proposalId, seller, buyer, asset, quantity, price, gross, fee, feeRecipient)` | Vínculo entre as carteiras, ativo e quantidade negociados, preço, principal, tarifa e carteira que a recebeu. |
| `FeeUpdated(oldBps, newBps)` | Tarifa anterior e nova. |
| `FeeRecipientUpdated(oldRecipient, newRecipient)` | Carteiras anterior e nova que recebem a tarifa. |
| `AssetListed(asset, listed)` | Endereço do ativo e inclusão ou remoção da lista. |
| `MarketPaused(by)`, `MarketUnpaused(by)` | Mudança de disponibilidade e endereço do operador. |

`getOffer` e `getProposal` retornam os registros e o estado calculado, inclusive expiração e perda de validade por indisponibilidade da oferta. `offerHash` e `termsHash` vinculam termos já observáveis à operação. Esses resumos verificam integridade. O histórico permite ligar comprador, vendedor, preço e tarifa, analisar comportamento de negociação e correlacionar liquidações com eventos ERC-20. Propostas canceladas e vencidas também revelam intenção comercial. A consulta de pré-validação do mercado pode expor qual transferência falharia e o motivo.

## Medidas e limites

- Use carteiras e dados sintéticos no ambiente de demonstração. Mantenha qualquer cadastro civil e a associação entre pessoa e carteira fora da rede, com acesso restrito. Use rótulos fictícios nos nomes e símbolos dos ativos e mantenha a tabela de grupos restrita aos responsáveis.
- A API converte falhas em mensagens fixas. Ela descarta da resposta endereços, saldos, identificadores, prazos, resumos criptográficos e demais argumentos recebidos. O texto de recebimento informa apenas que a operação não é possível para o destinatário. Em falhas de liquidação, o texto não identifica a parte, transferência ou motivo interno. O cliente deve aplicar a mesma regra antes de exibir dados brutos da carteira ou do provedor.
- O código `Reason` ainda identifica a classe da falha quando fornecido explicitamente pelo cliente. As funções on-chain permitem consultas diretas e revelam mais informações do que a API. Mudanças de credencial, transações, saldos e histórico de ofertas continuam públicos. Revogar um registro e cancelar uma ordem só mudam o estado atual.
- A publicação de valores agregados do custodiante dispensa o envio de extratos individuais. A correlação entre carteiras e fontes externas continua possível. A aprovação de uma política de uso real depende de avaliar essa exposição, inclusive o acesso público a prazo e grupo da credencial.
