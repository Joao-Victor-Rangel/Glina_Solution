# Revisao adversarial cruzada das especificacoes Certora (Codex, somente leitura, sessao independente)

Voce NAO escreveu estas especificacoes; outra sessao escreveu. Seu papel e o de revisor hostil. Fundamentacao independente: `SPEC.md` (3.1 a 3.4, 4.1 a 4.3, 5, 10.2). Leia `verification/certora/**` (specs, confs, harness, mutantes, scripts), `contracts/src/*.sol`, `verification/z3/correspondencia.md`, `docs/verificacao-formal.md`, `docs/reviews/build-certora.md` e o achado SEC-1 em `docs/review-log.md`.

Procure, com exemplos concretos:
1. Provas vacuas ou fracas: `require` que exclui o caso interessante; summaries (`NONDET`, `ALWAYS`, `DISPATCHER`, ghosts de ecrecover) que tornam a regra trivial; `init_state axiom` ou hooks que nao correspondem ao layout real de storage da OZ 5.6.1; invariantes com `preserved` que assumem o que deveriam provar; `requireInvariant` circular; regras `satisfy` que nao exercitam o caminho que a regra irma assume.
2. Lacunas de cobertura: propriedade da SPEC 3.3/ADR sem regra; funcao publica nao coberta por regra parametrica; contratos ligados por `link` de forma que esconde um caminho (ex.: mercado com tokens arbitrarios); propriedades que o Z3 prova e o CVL nao formaliza, ou o contrario; os `Reason` devolvidos pelas visoes (precisao do motivo, nao so OK/nao-OK) que a interface usa para explicar ao usuario.
3. Mutantes: para cada mutante, a regra que deveria pegar realmente falharia (raciocine sobre o codigo)? Proponha mutantes que sobreviveriam a TODAS as regras atuais (guardas de jurisdicao, pausa, allowance, expiracao de credencial, cobertura arredondada, tesouraria congelada, sequencia do oraculo, separacao de papeis).
4. Erros de modelagem: unidades, arredondamento (`ceil` da cobertura, tarifa), `uint64` do relogio, `mathint` vs overflow, `env` diferentes entre consulta e execucao, `e.msg.value`.
5. Reprodutibilidade: scripts dependem de pastas ignoradas pelo git? caminhos absolutos? funciona num clone limpo e no CI?

Formato em portugues: tabela (severidade, arquivo:linha, problema, contraexemplo ou mutante sobrevivente, correcao proposta em CVL), depois lista de regras que voce considera fortes e por que. Nao edite arquivos. Nao rode nada na nuvem.
