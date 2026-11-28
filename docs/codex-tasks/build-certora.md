# Tarefa de implementacao para o Codex: infraestrutura de verificacao formal Certora CVL

Voce e o IMPLEMENTADOR. Depois o Claude faz revisao adversarial e uma sessao independente do Codex faz revisao cruzada. Fundamentacao cientifica independente: `SPEC.md` (secoes 3.1 a 3.4, 4.1, 4.2, 4.3, 5, 10.2). Leia tambem `contracts/src/*.sol`, `docs/adr/0001-single-movement-point.md`, `docs/verificacao-formal.md`, `verification/z3/` (modelo, propriedades, `correspondencia.md`) e os rascunhos atuais em `verification/certora/` (rodada anterior; voce pode reescreve-los).

## Regras

- NAO envie nada para a nuvem da Certora e nao use chave de acesso (servico com acesso pendente e que pode ter custo). So execucao local: `certoraRun <conf> --compilation_steps_only` (compila o codigo e checa sintaxe/tipos do CVL sem pedir verificacao). Ambiente local pronto: `verification\.venv\Scripts\certoraRun.exe` (certora-cli 8.20.3), Java em `verification\.tools\jdk-21.0.13.1+2` (defina `JAVA_HOME` e `PATH` so no processo), solc 0.8.28 em `verification\.tools\solc.exe` (use `--solc` na linha de comando ou `solc` relativo no conf; nao coloque caminho absoluto da maquina no conf).
- Sem rede, sem commit, sem push. Nao altere `contracts/src`. Harnesses e mocks ficam em `verification/certora/harness/`.
- Nunca declare propriedade "verificada" sem resultado do Prover. Nesta rodada o status maximo possivel e "compila e tipa localmente". Use exatamente estes rotulos: `especificada`, `compila-local`, `verificada-prover` (nenhuma ainda), `contraexemplo`.

## O que construir

Para CADA contrato: `TokenizedCurrency`, `RestrictedShare`, `SecondaryMarket`, `ReserveOracle`, `IdentityRegistry`, um `.spec` e um `.conf` em `verification/certora/` (com harness quando precisar expor estado ou ligar contratos: registro, oraculo, tokens do mercado). Priorize, nesta ordem, e marque cada regra com a propriedade da SPEC que ela formaliza:

1. Preservacao do espaco admissivel Omega: invariantes de estado (SPEC 3.1/3.3) separados das guardas dependentes do tempo (SPEC 3.2); `saldoTravado <= saldo`; teto respeitado em toda entrada; estado restrito apos reduzir teto ou deficit (nao e violacao, mas nao pode piorar).
2. Conservacao: soma dos saldos == totalSupply (ghost + hook de SSTORE no mapeamento de saldos do ERC20 da OZ 5.6.1, com `init_state axiom`); transfer/transferFrom nao mudam o supply; issue/redeem mudam exatamente pelo valor; supply == emitido - resgatado.
3. Completude e seguranca da autorizacao: regra parametrica sobre TODAS as funcoes (`method f`) mostrando que qualquer mudanca de saldo de uma conta acontece so por caminho autorizado e passa pelas 4 guardas e pela pausa; equivalencia `canTransfer`/`canTransferFrom`/`canIssue` == sucesso da execucao (as duas direcoes: OK implica nao reverte por guarda; nao-OK implica reverte), com `lastReverted`.
4. Lastro: apos `issue` na moeda, `R >= ceil(k*(L+q)/10000)` com atestacao valida e nao vencida; atestacao vencida ou deficit bloqueiam emissao; resgate nao e bloqueado pelo lastro; oraculo: sequencia estritamente crescente, sem replay, dominio EIP-712 (chain, verificador, token), so atestador autorizado (modele `ecrecover` por summary/ghost e documente a hipotese).
5. Liquidacao atomica (`SecondaryMarket.acceptProposal`): ou as 3 pernas acontecem com os valores do `termsHash` ou nenhuma (`@withrevert` + comparacao de saldos antes/depois); tarifa <= maxFee e <= MAX_FEE_BPS; oferta/proposta consumidas uma unica vez; versoes de politica e tesouraria congeladas; mercado nunca retem saldo. Use tokens reais do projeto no harness (nao mocks permissivos) para a regra principal e documente o que muda com tokens arbitrarios (achado ALTO da auditoria SEC-1 em `docs/review-log.md`).
6. Controle de acesso administrativo: para cada funcao privilegiada, quem chama sem o papel reverte; quais papeis podem conceder quais; `IdentityRegistry`: validade maxima, revogacao efetiva, sem PII.
7. Prevencao de provas vacuas: para cada regra e invariante relevante, uma regra `satisfy` de alcancabilidade (o caminho feliz existe), configuracao `rule_sanity: "basic"` nos confs, e um conjunto de MUTANTES em `verification/certora/mutantes/` (copias de contratos com uma guarda removida ou invertida, ex.: tirar a checagem de teto, de carencia, de cobertura, de atomicidade) com conf `mutations` ou confs separados mostrando qual regra deveria pegar cada mutante. Registre a matriz mutante x regra esperada.

## Execucao local obrigatoria

- Rode `certoraRun <conf> --compilation_steps_only` para CADA conf (inclusive mutantes) e cole as saidas reais. Corrija ate todos compilarem e tiparem. Se algum recurso do CVL nao for aceito por esta versao, ajuste e registre.
- Script `verification/certora/check-local.ps1` que roda todos os confs em modo local e falha se algum falhar; script `verification/certora/run-cloud.ps1` que SO roda com `-Confirm` e `CERTORAKEY` definida, com aviso de custo, para o humano usar quando o acesso sair.

## Documentacao

- `verification/certora/README.md`: como rodar local e na nuvem, hipoteses (summaries, `optimistic_loop`, loop_iter, ecrecover, tempo do bloco, harnesses, tokens confiaveis), limitacoes.
- Atualize `docs/verificacao-formal.md`: tabela propriedade x Z3 x fuzz/invariante x Certora (rotulo) x evidencia, e relacione cada regra CVL com o teorema Z3 correspondente e com a secao da SPEC.
- `docs/reviews/build-certora.md`: arquivos, decisoes, saidas dos comandos, hipoteses, o que fica para o Prover, pontos para decisao humana.
- Mensagem final: resumo com contagem de regras/invariantes por contrato, status local de cada conf e lista de mutantes.
