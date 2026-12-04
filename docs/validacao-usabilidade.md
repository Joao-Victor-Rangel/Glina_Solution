# Validação exploratória de usabilidade: protocolo

> **Situação em 2026-12-03: validação humana pendente.** Nenhuma sessão com participantes foi feita, e este documento não traz resultados. Os agentes de IA que prepararam o protocolo não recrutam pessoas, não aplicam o teste e não preenchem respostas. Os resultados só entram aqui depois de coletados pelo responsável humano.

## Objetivo e alcance

O objetivo é observar se pessoas sem treinamento entendem a proposta do Nexus_AI e conseguem fazer as tarefas centrais da versão pública sem ajuda. Com cinco participantes, a avaliação é **exploratória**: aponta atritos e problemas de compreensão, mas não permite generalização populacional nem comparação estatística.

- **Versão testada:** https://nexus-ai-glina.vercel.app. Registrar o commit em produção no dia da sessão.
- **Natureza dos dados:** ativos, reservas e valores são fictícios. Nenhum fundo real é usado. As tarefas não exigem carteira, chave ou assinatura.

## Participantes

- **Perfil:** cinco voluntários adultos, sem envolvimento no desenvolvimento do projeto. Convidar perfis variados, como quem usa app de banco e quem não conhece blockchain.
- **Critério de exclusão:** ter visto a demonstração ou o código antes.
- **Identificação:** P1 a P5. Nenhum nome, e-mail, carteira ou outro dado pessoal entra neste repositório.

## Consentimento (ler antes de começar)

> Você vai usar um protótipo acadêmico com dados fictícios por cerca de 20 minutos. Estamos avaliando o sistema, não você. Você pode parar a qualquer momento, sem justificar. Vamos anotar tempo, cliques que travaram e seus comentários, sem gravar voz, rosto nem tela, salvo se você autorizar. Não digite dados pessoais, senhas ou chaves em nenhum campo. Você concorda em participar?

Registrar só "sim" ou "não" e a data. Se a resposta for "não", não aplicar.

## Procedimento

1. Navegador limpo, em janela anônima, na página inicial. O facilitador lê cada tarefa em voz alta e entrega o texto impresso.
2. **Sem ajuda durante a tarefa.** Se o participante perguntar, responder "faça como achar melhor". Pedir que pense em voz alta.
3. Limite de 4 minutos por tarefa. Se passar, marcar como "não concluída" e seguir.
4. Depois de cada tarefa, duas perguntas: "O que aconteceu?" e "Quão fácil foi, de 1 a 5?"
5. Ao final, aplicar o SUS (opcional) e uma pergunta aberta: "O que você mudaria?"

## Tarefas

| # | Tarefa lida ao participante | Concluída quando | Onde fica |
|---|---|---|---|
| T1 | "Olhando só esta página, explique com suas palavras para que serve o sistema." | A explicação menciona transferência ou câmbio com regras verificadas antes de executar | `/` |
| T2 | "Simule uma transferência que o sistema autoriza e outra que ele bloqueia." | As duas simulações aparecem com resultados opostos | `/compliance` |
| T3 | "Na transferência bloqueada, diga por que foi bloqueada e o que a pessoa deveria fazer." | O participante repete o motivo e a ação sugerida pela tela | `/compliance`, `/explicacoes` |
| T4 | "Faça uma negociação no modo demonstração e diga se houve acordo e por qual preço." | O participante lê o resultado da mesa: acordo e preço, ou motivo de não acordo | `/mercado` |
| T5 | "Encontre o resultado da renegociação do orçamento compartilhado e onde ficam as evidências de auditoria." | O participante aponta o resultado no escritório e chega à página de auditoria | `/mercado/escritorio`, `/auditoria` |

Antes da primeira sessão, o responsável deve conferir que as cinco tarefas funcionam na versão pública do dia, sem carteira. Se a mesa de IA estiver sem orçamento, a negociação roda pela regra. Registrar o modo que apareceu.

## Métricas

| Métrica | Como medir |
|---|---|
| Conclusão por tarefa | concluída, parcial ou não concluída, pelo critério da tabela |
| Tempo por tarefa | do fim da leitura até a conclusão ou a desistência, em segundos |
| Compreensão do motivo de rejeição (T3) | correta, parcial ou incorreta, comparada com o texto da tela |
| Facilidade percebida | 1 a 5 após cada tarefa |
| Confiança percebida | 1 a 5 ao final: "Você confiaria nesse tipo de verificação antes de uma transferência?" |
| Erros e atritos | descrição curta de onde travou e o que tentou |
| SUS (opcional) | 10 itens padrão, escore de 0 a 100 |

O escore SUS não é porcentagem de satisfação. Cálculo padronizado: nos itens ímpares, somar (resposta − 1); nos pares, somar (5 − resposta); multiplicar o total por 2,5. Com cinco pessoas, relatar os cinco escores e a mediana, sem intervalo de confiança.

## Ficha de registro (uma por participante)

```
Participante: P_   Data: ____   Consentimento: sim/não   Commit em produção: ______
Modo da mesa (T4): ia / regra / misto

Tarefa | Conclusão (C/P/N) | Tempo (s) | Facilidade (1-5) | Observações
T1     |                   |           |                  |
T2     |                   |           |                  |
T3     |                   |           |                  | Motivo entendido: correto/parcial/incorreto
T4     |                   |           |                  |
T5     |                   |           |                  |

Confiança (1-5): __   SUS (opcional): itens 1..10 = _ _ _ _ _ _ _ _ _ _   escore = ___
Comentários espontâneos:
```

## Resultados

**Ainda não há resultados.** Esta seção fica vazia até que as fichas reais existam. Quando houver, ela deve trazer:

- a tabela de conclusão e de tempo por tarefa e participante;
- os atritos agrupados por tela;
- os escores SUS individuais, se aplicados;
- as mudanças feitas depois, com o commit de cada uma.

## Limitações previstas

- **Amostra:** cinco participantes, por conveniência e sem randomização. Os resultados são exploratórios.
- **Facilitador:** é o próprio responsável pelo projeto, o que pode induzir respostas mais positivas.
- **Versão:** a versão pública pode mudar entre sessões. Registrar o commit de cada uma.
- **Escopo:** as tarefas não incluem assinatura com carteira, então a usabilidade do fluxo on-chain completo fica fora desta avaliação.
