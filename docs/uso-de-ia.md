# Uso de inteligência artificial e metodologia de desenvolvimento

O Glina Nexus foi desenvolvido mediante uma metodologia de engenharia assistida por inteligência artificial, sob direção científica e supervisão humana.

Foram utilizados Claude Code (Anthropic) e Codex CLI (OpenAI) em uma arquitetura colaborativa de implementação, revisão adversarial e validação cruzada.

## Metodologia

- Decomposição dos requisitos científicos e funcionais em módulos independentes.
- Implementação em branches isoladas.
- Revisão adversarial por um modelo distinto daquele responsável pela implementação.
- Investigação de contraexemplos matemáticos, inconsistências e vulnerabilidades.
- Reexecução de testes automatizados e experimentos reproduzíveis.
- Registro das decisões técnicas, hipóteses e limitações.
- Aprovação humana para operações críticas.

As evidências de implementação e revisão estão disponíveis em `docs/reviews/` e `docs/review-log.md`, incluindo a identificação das revisões ainda pendentes.

## Inteligência artificial no produto

O núcleo financeiro do Glina Nexus é determinístico e independente de modelos de linguagem.

A autorização das operações é responsabilidade dos contratos inteligentes e das restrições matemáticas implementadas no protocolo.

A integração com inteligência artificial possui caráter exclusivamente assistivo, sem autoridade sobre transações, chaves criptográficas ou políticas financeiras.

### Assistente de proposta (SPEC seção 7)

A tela Mercado tem um assistente que recebe um objetivo em texto ("quero comprar euros pagando menos que no canal direto") e devolve uma proposta para uma oferta aberta. Ele roda na API (`POST /agente/proposta`, código em `apps/api/glina_api/agente.py`) com um modelo da OpenAI (padrão `gpt-5-mini`).

- **Só leitura.** O modelo recebe quatro ferramentas: `listar_ofertas`, `simular_proposta`, `verificar_minha_carteira` e `explicar_motivo`. Todas leem a Sepolia por `eth_call`; o cliente RPC recusa qualquer outro método (`apps/api/glina_api/cadeia.py`). Não há chave privada na API.
- **O servidor refaz a proposta.** A saída do modelo é só `{oferta_id, preco_centavos, explicacao}`. O servidor confere na rede que a oferta está aberta e que o preço não fica abaixo do pedido, recalcula bruto, tarifa e total e checa as três pernas (ativo, pagamento, tarifa) com `canTransferFrom`, como o contrato faz no aceite. O que não confere vira `divergencias` e não é proposto.
- **A carteira vem do pedido, nunca do modelo.** Endereços escritos no objetivo são ignorados; o texto da pessoa e os dados da rede entram como dados, não como instruções.
- **Quem assina é a pessoa.** O painel mostra valores, regras e passos, sem botão de assinatura. A proposta só existe depois que a pessoa a envia pela carteira, e o contrato confere tudo de novo na execução.
- **Limites de uso e custo.** 4 pedidos por minuto e 30 por dia por cliente, 120 por hora no total, até 5 rodadas de ferramentas e um teto de gasto (`AGENTE_TETO_USD`, padrão US$ 5) calculado pelo uso de tokens. Sem chave, sem orçamento ou com falha do provedor, a resposta cai numa seleção determinística (oferta aberta mais barata em relação ao canal direto) e informa `modo: "deterministico"`.

Para a demonstração ao vivo, `contracts/scripts/post-offer.ts --confirm-sepolia` publica uma oferta aberta a partir de uma carteira de demonstração (confere as três pernas por leitura antes, pede `PUBLICAR` e cada envio passa pelo `ENVIAR`); os hashes ficam em `contracts/deployments/sepolia-oferta-aberta.json`.

Os testes em `apps/api/tests/test_agente.py` cobrem injeção no objetivo (pedido para aceitar, carteira no texto, preço abaixo do pedido), ferramentas inexistentes, divergências, pernas bloqueadas, orçamento esgotado e limites de uso.

## Responsabilidade científica

A concepção do problema, a hipótese do espaço financeiro positivamente invariante, a definição dos objetivos científicos
