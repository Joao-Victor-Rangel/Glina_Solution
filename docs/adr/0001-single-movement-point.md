# ADR 0001 — Guardas num ponto unico de movimentacao, politica dentro do ativo

Data: 28/11/2026. Status: aceita (revisavel apos revisao do Codex).

## Contexto
O SPEC (4.1) lista IdentityRegistry, PolicyRegistry, ComplianceEngine, RestrictedShare e TokenizedCurrency como modulos, e permite simplificar se o prazo exigir. O requisito central (R01, propriedade "Autorizacao" da 3.3) e que nenhum caminho mova saldo sem passar pelas regras.

## Decisao
- `IdentityRegistry` separado e compartilhado por todos os ativos: so sinal de verificacao, grupo de elegibilidade opaco (0–255) e validade.
- `CompliantToken` (abstrato, ERC-20 da OpenZeppelin 5.6.1) concentra politica, guardas e papeis. PolicyRegistry e ComplianceEngine ficam dentro dele.
- Todas as movimentacoes passam por `_update`: `transfer`, `transferFrom`, `_mint` (via `issue`) e `_burn` (via `redeem`).
- Uma funcao `_check` alimenta tanto `canTransfer`/`canIssue` (pre-validacao da interface) quanto a execucao. Assim a tela e o contrato nao divergem; o teste de fuzz verifica isso.
- `RestrictedShare` (0 casas) e `TokenizedCurrency` (2 casas, codigo ISO) sao contratos distintos, mantendo cotas e moedas separadas.
- Sem proxy no MVP.

## Consequencias
- Menos chamadas externas por transferencia (so ao registro de identidade): melhor para gas (R08).
- Mudar a logica das guardas exige novo deploy, nao upgrade. Parametros mudam por `setPolicy` com papel, limites e versao.
- O operador (`spender`) de `transferFrom` nao precisa de credencial: as guardas valem para quem envia e quem recebe. Isso permite que o contrato de mercado (R03) liquide por allowance sem escrow.
- Carencia: aplicada so na emissao, somando a trava vigente e estendendo o prazo ao maior (conservadora: nunca libera antes). Recebimento no secundario nao gera carencia.
- Concentracao: teto absoluto por carteira, nao por pessoa (SPEC 3.3). Reduzir o teto nao confisca, so impede receber mais.
- Resgate (`redeem`) e administrativo e nao passa pelas guardas, para permitir a saida de carteira revogada.
