# Tarefa de implementacao para o Codex: R05 explicacoes em portugues, privacidade e API minima

Voce e o IMPLEMENTADOR desta rodada. O Claude fara a revisao adversarial depois. Leia antes: `SPEC.md` (secoes 2.1, 4, 4.2, 4.4, 7, 8, 9, 13, 14), todos os contratos em `contracts/src/*.sol`, `economics/glina_econ/*.py` e `economics/README.md`.

## Regras

- Trabalhe so dentro deste repositorio. Nao rode `git commit`, `git push`, nem altere branches. Nao use rede: dependencias ja instaladas em `apps/api/.venv` (Python 3.12, fastapi, uvicorn, httpx, pycryptodome, numpy, scipy, pytest).
- Nao altere `contracts/` nem `economics/`. Se achar problema neles, descreva no relatorio com contraexemplo.
- Nao invente resultados: tudo o que o relatorio afirma vem de comando executado com saida real.
- Nenhum endpoint assina transacoes, guarda chaves ou altera politicas (SPEC 7 e 9).

## O que construir

1. `apps/api/glina_api/explicacoes.py`: catalogo deterministico que mapeia CADA membro do `enum Reason` de `CompliantToken.sol` e CADA `error` customizado declarado em `contracts/src/*.sol` (incluindo o mercado e o oraculo de lastro) para `{codigo, titulo, explicacao, acao_sugerida, quem_resolve (investidor|gestor|emissor|custodiante|sistema), severidade}` em portugues claro para leigo.
   - Privacidade: a explicacao nunca revela dados de terceiros (ex.: em `RECIPIENT_NOT_APPROVED` diga que o destinatario nao esta habilitado para receber, sem prazo, grupo ou motivo do outro). A explicacao para o proprio usuario pode citar os parametros dele quando fornecidos.
   - Decodificar revert data: dado o hex de retorno de uma chamada, identificar o erro pelo seletor (keccak-256 da assinatura, use `Crypto.Hash.keccak` do pycryptodome), decodificar argumentos ABI simples (address, uint, enum/uint8, bytes32) e devolver a explicacao. O mapeamento de seletores deve ser calculado das assinaturas extraidas do codigo-fonte, nao digitado a mao.
2. `apps/api/glina_api/main.py` (FastAPI): `GET /health`, `POST /explain` (aceita `reason` por nome ou indice, `error` por nome, ou `revert_data` hex), `POST /quote` (envolve `glina_econ` para o exemplo 6.1 e entradas do usuario, devolvendo a memoria de calculo), `GET /policies/catalogo` (lista o catalogo). Validacao de entrada por esquema (pydantic) e respostas com erro claro em portugues. Faca `glina_econ` importavel via configuracao (ex.: `pythonpath` no pytest.ini e ajuste de `sys.path` documentado), sem copiar o pacote.
3. `docs/privacidade-onchain.md`: inspecao dos dados on-chain. Para cada contrato, liste toda variavel de estado e todo evento, o que expoem e por que nao ha dado civil (nome, CPF, documento). Inclua o que um observador externo consegue inferir (ex.: grupo de elegibilidade e validade da credencial sao publicos) e as mitigacoes/limitacoes.
4. Testes em `apps/api/tests/`:
   - completude: um teste que extrai do codigo-fonte Solidity todos os membros de `Reason` e todos os `error X(...)` e falha se algum nao tiver entrada no catalogo (e se houver entrada orfa);
   - seletores: para pelo menos 5 erros, codifique revert data a mao (seletor + argumentos) e confira a decodificacao; inclua um erro desconhecido;
   - privacidade: nenhuma explicacao de erro sobre a contraparte contem campos dela; textos sem termos tecnicos crus como "revert" ou "bytes32" no titulo;
   - endpoints com `fastapi.testclient`, incluindo `/quote` reproduzindo os numeros do exemplo 6.1 (os mesmos que `economics/tests/test_pricing.py` afirma) e entradas invalidas.

## Entrega

- Rode `apps\api\.venv\Scripts\python -m pytest` dentro de `apps/api` e cole a saida real no relatorio.
- `apps/api/README.md` curto: como rodar (`uvicorn`), endpoints, limites.
- `docs/reviews/build-r05.md`: arquivos, decisoes, comandos e saidas, limitacoes, pontos para decisao humana.
- Mensagem final: resumo e resultado do pytest.
