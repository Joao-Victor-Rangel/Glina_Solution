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

### Mesa de negociação com agentes de IA (SPEC seções 6.3 e 7)

Na tela Mercado, dois agentes de IA negociam em rodadas: um representa o vendedor e o outro o comprador. A pessoa informa a moeda, a quantidade, o mínimo líquido do vendedor, o máximo do comprador (com tarifa) e o estilo de cada lado (firme, equilibrado ou flexível). Roda na API (`POST /agente/negociacao`, código em `apps/api/glina_api/negociacao.py`), com resposta em NDJSON para os lances aparecerem ao vivo.

- **Cada agente só conhece o próprio limite.** O limite entra nas instruções do lado dono dele e nunca no histórico do outro. Se a fala de um agente citar o próprio limite, o servidor troca o número por `•••` antes de repassar.
- **O servidor arbitra cada lance.** Preço além do próprio limite vai para o limite; recuo em relação ao lance anterior mantém o anterior; lance que cruza o da outra parte vira aceite pelo preço dela; aceite fora do limite é recusado; desistência antes da 3ª rodada vira manutenção. Cada ajuste aparece na tela com o motivo, e a fala do modelo é trocada pela fala padrão quando o preço muda.
- **Resultado explicado.** No fim, o servidor mostra a faixa em que os dois ganham, o ponto de Nash (preço inteiro que maximiza o produto dos ganhos, seção 6.3), a distância do acordo até ele, a comparação com o canal direto e, se as duas carteiras forem informadas, as três pernas na Sepolia. Se já houver oferta aberta do vendedor que sirva, os passos apontam para ela. Sem faixa viável, a resposta diz que não há acordo possível com aquela tarifa.
- **Sem IA, a mesa continua.** Sem chave, sem orçamento ou com falha do provedor, o lado afetado passa a uma regra de concessão dependente do tempo (sai do canal direto da outra ponta e chega ao próprio limite no último lance). A resposta informa `modo` `ia`, `regra` ou `misto`.
- **Do acordo ao aceite, sem carteira.** O botão “Levar o acordo para a simulação” cria a oferta e a proposta no simulador do navegador, para revisar e simular o aceite.

Os testes em `apps/api/tests/test_negociacao.py` cobrem faixa e ponto de Nash, limites, recuo, cruzamento, aceite inválido, limite vazado na fala, desistência, falha do provedor, orçamento esgotado, pernas, oferta existente e a rota NDJSON.

### Assistente de proposta (API)

A rota `POST /agente/proposta` (código em `apps/api/glina_api/agente.py`) continua disponível: recebe um objetivo em texto ("quero comprar euros pagando menos que no canal direto") e devolve uma proposta para uma oferta aberta, com um modelo da OpenAI (padrão `gpt-5-mini`). Na tela, ela foi substituída pela mesa de negociação.

- **Só leitura.** O modelo recebe quatro ferramentas: `listar_ofertas`, `simular_proposta`, `verificar_minha_carteira` e `explicar_motivo`. Todas leem a Sepolia por `eth_call`; o cliente RPC recusa qualquer outro método (`apps/api/glina_api/cadeia.py`). Não há chave privada na API.
- **O servidor refaz a proposta.** A saída do modelo é só `{oferta_id, preco_centavos, explicacao}`. O servidor confere na rede que a oferta está aberta e que o preço não fica abaixo do pedido, recalcula bruto, tarifa e total e checa as três pernas (ativo, pagamento, tarifa) com `canTransferFrom`, como o contrato faz no aceite. O que não confere vira `divergencias` e não é proposto.
- **A carteira vem do pedido, nunca do modelo.** Endereços escritos no objetivo são ignorados; o texto da pessoa e os dados da rede entram como dados, não como instruções.
- **Quem assina é a pessoa.** O painel mostra valores, regras e passos, sem botão de assinatura. A proposta só existe depois que a pessoa a envia pela carteira, e o contrato confere tudo de novo na execução.
- **Limites de uso e custo.** 4 pedidos por minuto e 30 por dia por cliente, 120 por hora no total, até 5 rodadas de ferramentas e um teto de gasto (`AGENTE_TETO_USD`, padrão US$ 5) calculado pelo uso de tokens. Sem chave, sem orçamento ou com falha do provedor, a resposta cai numa seleção determinística (oferta aberta mais barata em relação ao canal direto) e informa `modo: "deterministico"`.

Para a demonstração ao vivo, `contracts/scripts/post-offer.ts --confirm-sepolia` publica uma oferta aberta a partir de uma carteira de demonstração (confere as três pernas por leitura antes, pede `PUBLICAR` e cada envio passa pelo `ENVIAR`); os hashes ficam em `contracts/deployments/sepolia-oferta-aberta.json`.

Os testes em `apps/api/tests/test_agente.py` cobrem injeção no objetivo (pedido para aceitar, carteira no texto, preço abaixo do pedido), ferramentas inexistentes, divergências, pernas bloqueadas, orçamento esgotado e limites de uso.

## Responsabilidade científica

A concepção do problema, a hipótese do espaço financeiro positivamente invariante, a definição dos objetivos científicos
