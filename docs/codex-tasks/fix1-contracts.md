# Rodada FIX-1: correcoes de contrato a partir da revisao de seguranca SEC-1

Contexto: projeto academico (hackathon) de contratos proprios em testnet com dados ficticios. Voce e o IMPLEMENTADOR; o Claude revisa depois e uma sessao independente faz nova revisao. Leia: `docs/review-log.md` (secao SEC-1 e a triagem), `docs/reviews/codex-security-audit.md`, `SPEC.md` (3, 4.1 a 4.3, 5, 10.1), `docs/adr/0001-single-movement-point.md`, `contracts/src/*.sol`, `contracts/test/*.sol`, `docs/verificacao-formal.md`, `docs/reviews/round-cvl2.md`.

## Regras

- Sem rede, sem commit/push, sem deploy, sem nuvem Certora. Toolchains ja ligadas: `contracts/node_modules`, `apps/web/node_modules`, `apps/api/.venv`, `economics/.venv`, `verification/.venv`, `verification/.tools` (Java e solc para `verification/certora/check-local.ps1`).
- Nao enfraqueca guardas, invariantes nem testes existentes. Um teste existente so pode mudar se a interface mudou de proposito; registre cada caso.
- Uma decisao arquitetural por mudanca de escopo: escreva `docs/adr/0002-fix1-mercado-e-compromissos.md`.

## Correcoes (na ordem)

1. Entrega verificavel no mercado (achado alto): o mercado nao pode depender de um token arbitrario para provar a propria entrega. Escolha e justifique no ADR uma admissao de ativos que so aceite tokens do projeto (ex.: lista fixada na construcao, ou registro de ativos cuja implementacao e conhecida e que compartilham o mesmo `IdentityRegistry`), aplicada tambem ao token de pagamento do construtor. Mantenha a checagem de delta como defesa adicional. Testes com o dublo de ERC-20 nao conforme ja existente nos testes: a listagem/construcao deve ser recusada.
2. Termos vistos pelo comprador (medio): `submitProposal` passa a receber a tesouraria esperada e os compromissos de politica esperados (versao E hash do conteudo da politica de cada token) e reverte com erro especifico se algo mudou entre a cotacao e a inclusao.
3. Compromisso de politica (baixo): o `termsHash` inclui o hash do conteudo da politica, nao so a versao. Exponha uma funcao de leitura `policyHash()` nos tokens se precisar.
4. Tarifa efetiva (achado da verificacao formal): impedir tarifa efetiva acima de `MAX_FEE_BPS` por causa do arredondamento para cima em ordens minusculas; escolha (rejeitar a ordem com erro especifico ou outra regra) e registre no ADR.
5. Mercado sem saldo (baixo): impedir que o endereco do mercado receba tokens fora da liquidacao, sem depender so do registrador (ou justifique no ADR por que basta o `check-deploy`).
6. Recredenciamento (medio): avalie uma "geracao" de credencial que invalide allowances anteriores a uma revogacao; implemente se for simples e seguro, senao documente o procedimento de recuperacao para endereco novo no ADR e no plano de operacao.
7. Renuncia do ultimo admin e procedimento do atestador (riscos operacionais): reforce `contracts/scripts/check-deploy.ts` e documente o procedimento do atestador (fotografia apos liquidacao do pagamento; reserva segregada por contrato).

Cada correcao: novos erros customizados em portugues no catalogo (`apps/api/glina_api/explicacoes.py`) para que o teste de completude continue passando; testes Solidity positivos e negativos; nenhum `Reason` existente muda de significado.

## Propagar a mudanca (tudo deve continuar verde)

- `contracts`: `npx hardhat test solidity` e `--test-profile deep`; `npm run gas` (regenera `docs/reports/gas.md`); Ignition em processo, `check-deploy.ts`, `smoke-sepolia.ts` locais.
- `verification/z3`: atualize modelo, propriedades e `correspondencia.md` para as novas guardas; `python -m pytest verification/z3 --basetemp verification/.pytest-tmp`.
- `verification/certora`: atualize specs/cenas; a regra da cena com token nao conforme deixa de ser "contraexemplo esperado" e passa a afirmar a recusa na admissao; `check-local.ps1` com todas as configuracoes passando.
- `apps/api`: catalogo e testes (`apps\api\.venv\Scripts\python -m pytest`), e `python -m glina_api.exportar` para `apps/web/src/data/explicacoes.json`.
- `apps/web`: `node scripts/export-abi.mjs`; ajuste a tela de Mercado para enviar os novos parametros de `submitProposal`; `npm run typecheck`, `npm test`, `npm run build` (com `NEXT_TELEMETRY_DISABLED=1`).
- `scripts/check-secrets.mjs` limpo.

## Entrega

- `docs/reviews/build-fix1.md`: tabela achado SEC-1 x decisao x mudanca x teste/regra; saidas reais de todos os comandos acima; riscos remanescentes; o que pede decisao humana.
- Mensagem final: resumo e resultado de cada suite.
