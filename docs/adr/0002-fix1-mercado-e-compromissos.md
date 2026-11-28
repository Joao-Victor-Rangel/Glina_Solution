# ADR 0002 — Mercado, compromissos e credenciais na FIX-1

**Estado:** adotado na FIX-1. Complementa o [ADR 0001](0001-single-movement-point.md), a SPEC 3, 4.1–4.3, 5 e 10.1 e a [triagem SEC-1](../review-log.md#auditoria-de-seguranca-sec-1-codex-somente-leitura--28112026).

## Admissão dos ativos

O mercado fixa no construtor o Keccak do bytecode de execução de `TokenizedCurrency`. O BRL precisa ter esse código, código de moeda `BRL`, duas casas decimais e um registro com bytecode de `IdentityRegistry`. A listagem exige o mesmo bytecode de moeda, o mesmo endereço de registro, duas casas e código de moeda não vazio e diferente de `BRL`. A autenticação antecede a consulta ao token. A verificação dos dois deltas de cada perna permanece, assim como a atomicidade do aceite.

`identity`, `currencyCode` e a precisão são gravados pelo construtor e seguem sem setter. Isso permite comparar o bytecode integral entre instâncias, inclusive o metadado de compilação. A decisão mantém a listagem administrativa de novas moedas compatíveis. Uma lista de endereços por implantação exigiria outra instância de mercado a cada ampliação. A equipe ainda escolhe e confere os endereços, os papéis e o lastro das instâncias. O hash autentica o comportamento do código, e a conferência de deploy atesta a configuração específica de BRL e EUR. Proxies, subclasses e recompilações com bytecode diferente ficam fora desta versão do mercado.

## Termos da proposta

`proposalCommitments(asset)` retorna a tesouraria e os pares versão/hash de ativo e BRL em uma leitura. O comprador envia esses dados junto com os campos anteriores de `submitProposal`. Uma divergência reverte antes de escrever o id. A proposta armazena os compromissos confirmados, e `termsHash` os inclui na codificação que o vendedor confirma. O aceite revalida as duas políticas e usa a tesouraria congelada. `PolicyVersionChanged`, `PolicyHashChanged` e `FeeRecipientChanged` distinguem os campos que divergiram.

`policyHash()` é `keccak256(abi.encode(Policy))`, em ordem `maxBalance`, `allowedGroups`, `lockupSeconds`. O compromisso cobre os parâmetros da política comum de movimentação. Credenciais, pausa, carência já aplicada, saldo e allowance são condições atuais revalidadas no aceite. Oráculo e cobertura regem a emissão. Se dois ramos reutilizarem a versão com parâmetros diferentes, o hash de conteúdo distingue os termos. A taxa pode variar até o aceite, sujeita a `maxFee` e ao teto efetivo.

## Tarifa efetiva

Preservamos o arredondamento para cima de bruto e tarifa. `submitProposal` e `acceptProposal` rejeitam com `EffectiveFeeTooHigh` quando `fee × 10.000 > gross × 200`. A faixa de aceitação inclui o limite exato e tarifa zero, inclusive para bruto de um centavo. Com taxa positiva, bruto inferior a 50 centavos sempre falha. Com 200 bps, um bruto de 585 centavos gera 12 centavos e também falha. A cotação e a prévia de pernas continuam retornando os valores calculados, o que permite explicar por que uma proposta aberta deixou de ser liquidável após um aumento de taxa. Arredondar para baixo nesses casos permitiria zerar a tarifa positiva em negociações pequenas.

## Mercado sem custódia

O admin raiz do registro exclui permanentemente o mercado da emissão de credenciais. A primeira listagem exige essa exclusão e saldo zero no ativo e no BRL. A proteção cobre emissões e transferências diretas ou delegadas de todos os tokens do projeto que compartilham o registro. O endereço continua autorizado a agir como operador ERC-20 após os titulares concederem allowance. A exclusão é irreversível e revogar um endereço excluído pelo fluxo comum é uma operação sem efeito.

Durante a configuração, antes da exclusão, o bootstrap controla o registro e o mercado ainda não pode listar ativos. O Ignition exclui o endereço antes da listagem e antes de conceder o papel de registrador operacional. A verificação do deploy exige a exclusão, saldo zero de cotas, EUR e BRL e recusa de emissão. O mecanismo abrange os tokens que consultam o registro. Ativos externos e moeda nativa podem seguir regras próprias.

## Gerações de credencial

Cada endereço tem uma geração `uint128`. A revogação incrementa a geração, e o recredenciamento após revogação incrementa novamente para invalidar autorizações feitas durante a quarentena. Uma renovação comum, inclusive após vencimento sem revogação, mantém a geração. A approval positiva associa as gerações do titular e do operador ao valor. `allowance`, `canTransferFrom` e o débito ERC-20 veem zero se qualquer geração divergir. A solução funciona para allowances finitas e infinitas sem enumerar operadores nem alterar as guardas de movimentação. A revogação preserva saldos e o resgate administrativo.

Para comprometimento de chave, a recuperação continua usando carteira nova sob controle do titular. As gerações revogam delegações históricas, mas quem tem a chave velha ainda pode assinar como titular se o endereço voltar a ser elegível. O roteiro para migração e atestação está no [plano de operação](../integracao-servicos.md#operação-da-fix-1).

## Governança e atestação

O deploy verifica a presença do root esperado nos seis contratos, a administração dos papéis e a saída do bootstrap. O procedimento de rotação concede e confirma acesso ao sucessor antes de retirar o anterior. Renunciar ao último `DEFAULT_ADMIN_ROLE` ainda congela a administração. Antes de um deploy externo, a equipe escolhe e testa a multisig e o quórum.

A reserva fictícia tem segregação por contrato e rede. A fotografia usa o saldo custodiado após a liquidação dos pagamentos dos resgates incluídos em `redeemedMark`, com evidência conciliada no mesmo corte. O oráculo verifica assinatura, sequência, prazo e limite do marcador. A comprovação do pagamento e a segregação dependem da operação do atestador.

## Compatibilidade

As alterações exigem novas instâncias quando houver implantação autorizada. `submitProposal` tem uma tupla adicional, `getProposal` expõe os dois hashes e `termsHash` mudou. Deploy, ABI, web e verificações precisam apontar para a mesma versão. O esquema de armazenamento mudou com as gerações e os campos de configuração escritos pelo construtor. A ordem e os significados de `Reason` seguem o ADR 0001.
