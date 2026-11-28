# Tarefa de correcao para o Codex: rodada CVL-2 das especificacoes Certora

Voce e o IMPLEMENTADOR. Duas revisoes adversariais independentes apontaram lacunas nas specs da rodada CVL-1:
- `docs/reviews/claude-certora-review.md` (Claude, achados C1 a C6);
- `docs/reviews/codex-certora-crossreview.md` (sessao independente do Codex, 18 achados).

Trate TODOS os achados das duas revisoes. Para cada um: corrija a spec/harness/mutante, ou justifique por escrito por que nao corrige (ex.: depende da correcao de contrato FIX-1 da auditoria SEC-1, ou e limite do Prover). Regras iguais as da rodada anterior: sem rede, sem nuvem Certora, sem chave, sem commit/push, sem alterar `contracts/src`. Toolchain local: `verification/certora/check-local.ps1` (Java e solc em `verification/.tools`).

Prioridades:
1. Mutantes sobreviventes apontados (entrega sem checagem de delta, debito de allowance omitido, papeis coincidentes ou concedidos por caminho indireto, pausa/expiracao/cancelamento sem escrita, motivo trocado, oraculo rotacionado, etc.): cada um vira um mutante em `verification/certora/mutantes/` com a regra que deve pega-lo. Matriz mutante x regra atualizada no README.
2. Precisao do `Reason` (C1): regra com a ordem de prioridade dos motivos usada pela interface.
3. Atomicidade com falha tardia: `persistent ghost` marcando pernas entregues, `satisfy` para falha na 2a e 3a perna, rollback completo (saldos, supply, allowances, status).
4. Allowance: pos-condicoes de `approve` e debito finito/infinito em `transferFrom` e no aceite.
5. Papeis: identificadores distintos; regra parametrica de que `hasRole`, `paused`, politica, versao e oraculo so mudam pelos seletores e atores previstos.
6. Invariantes do mercado sem pre-estado espurio (slots ocupados <= contador; criacao em slot novo), status derivado dos campos brutos e do relogio.
7. Lastro sob rotacao de oraculo e com oraculo arbitrario documentado.
8. Cena com token adversarial (SEC-1): regra que mostra o problema como contraexemplo esperado ate a FIX-1 (rotulo `contraexemplo`), sem esconder por `require`.
9. Tarifa efetiva (C3), consulta x papel de emissor (C4), codificacao UTF-8 dos comentarios (C5), reprodutibilidade em clone limpo/CI (C6: README + job manual opcional so de compilacao local).

Entrega:
- Rode `check-local.ps1` ate todas as configuracoes compilarem e tiparem; cole a saida real.
- `docs/reviews/round-cvl2.md`: tabela achado (id da revisao) x decisao x mudanca x regra/mutante que agora cobre; o que fica para o Prover; o que depende da FIX-1.
- Atualize `docs/verificacao-formal.md` e `verification/certora/README.md`.
- Mensagem final: resumo com contagens e status.
