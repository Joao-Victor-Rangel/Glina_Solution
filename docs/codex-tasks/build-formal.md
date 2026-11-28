# Tarefa de implementacao para o Codex: validacao matematica do espaco financeiro invariante (Z3, Certora, fuzz ampliado)

Voce e o IMPLEMENTADOR desta rodada. O Claude fara a revisao adversarial depois. Leia antes: `SPEC.md` (secao 3 inteira, 5, 10.2, 13, 14), `docs/adr/0001-single-movement-point.md`, `contracts/src/*.sol`, `contracts/test/*.sol` (em especial `Invariant.t.sol`, `MarketInvariant.t.sol`, `Reserve.t.sol`), `docs/review-log.md`.

## Regras

- Sem rede, sem commit, sem push. Dependencias: `verification/.venv` (Python 3.12, z3-solver, pytest, hypothesis) e `contracts/node_modules`. Nao adicione pacotes.
- Nao altere `contracts/src`. Se encontrar violacao, NAO corrija: produza o contraexemplo concreto (sequencia de chamadas e um teste Solidity que reproduz) e registre como achado de severidade.
- Nunca declare uma propriedade "provada" sem a saida do solver (`unsat` da negacao) registrada; diferencie: provado no modelo abstrato (Z3), testado por fuzz/invariante (amostra), especificado para Certora (nao executado: acesso pendente).
- Nao invente resultados. Cole saidas reais.

## O que construir

1. `verification/z3/modelo.py`: modelo abstrato do estado (saldos, supply, travas {amount, until}, credenciais {expira, grupo, ativa}, politica {teto, grupos, carencia}, pausa, reserva atestada R, k, resgatado, oferta/proposta/aceite) e das transicoes (transfer, transferFrom, issue, redeem, setPolicy, credencial issue/revoke, passagem do tempo, atestacao, liquidacao de 3 pernas). Use bitvectors de 256 bits ou inteiros com limites explicitos; documente a escolha e o que se perde.
2. `verification/z3/propriedades.py`: para cada propriedade da SPEC 3.3 e do ADR, prova indutiva (estado inicial em Omega; para toda transicao habilitada, Omega preservado), checando a NEGACAO (`unsat` = provado no modelo). No minimo: conservacao em transferencias; supply = emitido - resgatado; teto por carteira respeitado em toda ENTRADA (e o que acontece quando o teto e reduzido: estado restrito, nao violacao); saldo travado <= saldo; nenhuma movimentacao com carteira nao aprovada/expirada/grupo fora/pausa; cobertura de lastro apos emissao `R >= ceil(k*(L+q)/10000)`; atomicidade da liquidacao (ou as 3 pernas ou nenhuma); taxa <= maxFee e <= 2%; versoes de politica congeladas na proposta. Separe invariantes de estado de guardas dependentes do tempo (SPEC 3.2). Para propriedades que NAO sao invariantes indutivos sozinhos, encontre o reforco (invariante auxiliar) ou mostre o contraexemplo de inducao.
3. Testes de nao vacuidade: para cada guarda, mostre que existe transicao habilitada (`sat`) e que remover a guarda torna a negacao `sat` (mutacao do modelo). Teste Python `verification/z3/test_propriedades.py` que roda tudo e falha se algum resultado mudar.
4. Correspondencia modelo-codigo: `verification/z3/correspondencia.md` liga cada transicao e guarda do modelo a linha do Solidity (arquivo:linha) e lista as diferencas e hipoteses (ex.: overflow, reentrancia, ordem de checagem, arredondamento, tempo do bloco).
5. Certora: `verification/certora/` com specs CVL e confs para `CompliantToken` (via `RestrictedShare`/`TokenizedCurrency`) e `SecondaryMarket` cobrindo as mesmas propriedades (invariantes e regras parametricas), mais `README.md` de como rodar quando o acesso sair. Marque claramente: nao executado.
6. Fuzz ampliado: perfil de teste no Hardhat (ex.: `test.solidity` com perfil via `--test-profile deep` se suportado pela versao instalada, senao config separada documentada) com fuzz >= 10.000 execucoes e invariantes com mais sequencias/profundidade; novos invariantes de propriedade que faltem (ex.: soma dos saldos == supply com varias carteiras; liquidacao nunca parcial com tokens adversariais). Rode o perfil padrao (os 176 testes devem passar) e o perfil ampliado em tamanho que termine em ate ~20 minutos neste notebook de 8 GB; registre execucoes, profundidade, tempo e sementes reais.
7. `docs/verificacao-formal.md`: tabela propriedade x metodo (Z3 provado no modelo / fuzz-invariante amostrado / Certora especificado) x evidencia (comando e saida) x hipoteses e limites (SPEC 10.2: Z3 verifica o modelo, nao o bytecode).

## Entrega

- Rode `verification\.venv\Scripts\python -m pytest verification/z3 --basetemp verification/.pytest-tmp` e `npx hardhat test solidity` (e o perfil ampliado) em `contracts/`. Cole saidas reais.
- `docs/reviews/build-formal.md`: arquivos, resultados por propriedade, contraexemplos encontrados, limitacoes, pontos para decisao humana.
- Mensagem final: resumo com propriedades provadas no modelo, amostradas e so especificadas, e qualquer violacao encontrada.
