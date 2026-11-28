# Uso de inteligência artificial no desenvolvimento

A SPEC 13 pede que Claude e Codex alternem implementação e revisão adversarial, em branches isoladas, com evidências independentes, e que o uso de IA seja documentado. Este arquivo registra como isso foi feito.

## Ferramentas

- **Claude Code** (Anthropic, modelo Claude Opus): coordenação, implementação das primeiras rodadas (R01, R03, R04, R10 por subagentes), revisão de todas as rodadas do Codex, reexecução das suítes, integração e commits.
- **Codex CLI 0.172** (OpenAI): revisão somente leitura (`codex exec -s read-only`) nas primeiras rodadas e implementação nas rodadas seguintes (`-s workspace-write`, sem rede, sem commit), a partir de prompts versionados em `docs/codex-tasks/`.
- O **OpenClaw** foi usado só como ferramenta externa no início e abandonado por limite de memória; não é dependência do produto (SPEC 7).

## Rodadas

| Rodada | Implementou | Revisou | Registro |
|---|---|---|---|
| R01, R03, R04, R10 | Claude (sessão principal e subagentes) | Codex, somente leitura | `docs/reviews/codex-r0*.md`, `round-r*.md` |
| Análise econômica | Codex | Claude (32/32 números conferidos por script) | `research/` |
| R05 API, R08 gas, R09 Digital Twin | Codex | Claude (reexecução integral) | `docs/reviews/build-r0*.md` |
| R05 web, infraestrutura, Z3 | Codex | Claude (reexecução e teste no navegador) | `docs/reviews/build-*.md` |
| Auditoria SEC-1 | Codex, somente leitura | Claude (triagem) | `docs/reviews/codex-security-audit.md` |
| Certora CVL-1/CVL-2 | Codex | Claude e uma sessão independente do Codex | `docs/reviews/claude-certora-review.md`, `codex-certora-crossreview.md`, `round-cvl2.md` |
| FIX-1 | Codex (parou no limite de uso) | Claude (revisão e reexecução) | `docs/reviews/claude-fix1-review.md` |

## Regras seguidas

- Nenhum resultado foi aceito sem reexecução pelo outro agente; números de testes e simulações nos documentos vêm de comandos rodados.
- Implementador sem rede e sem permissão de commit; commits feitos após revisão, em nome do responsável humano.
- Implantações, transações, merges em `main` e serviços pagos só com aprovação humana explícita.
- Divergências matemáticas registradas com contraexemplo para decisão humana (ex.: ganho estrito vs. `U_i ≥ d_i`; objetivo da tarifa C no Digital Twin).

## IA no produto

O produto funciona sem IA: explicações e pré-validação são determinísticas. A integração com a OpenAI prevista no plano (`OPENAI_ENABLED=false` por padrão) apenas reformularia textos do catálogo, sem autoridade sobre transações, chaves ou políticas.

## Incidentes registrados

- Uma sessão do Codex foi interrompida pelo filtro automático de cibersegurança do provedor ao tratar de verificação formal; foi retomada com redação neutra a partir do estado parcial.
- A sessão da FIX-1 parou no limite de uso da conta; o Claude concluiu a verificação e documentou.
- A revisão independente do Codex sobre a FIX-1 fica pendente até haver crédito.
