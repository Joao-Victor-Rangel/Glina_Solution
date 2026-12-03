# Ordem de submissão ao Certora Prover

Executada em 2026-11-29 no **Prover clássico**, na franquia gratuita, com saldo pré-pago zero e `0 billed` em todos os jobs. As seis cenas rodaram nesta ordem. Na rodada Prover-1, três mutantes rodaram e morreram. Na rodada Prover-2, com as especificações reforçadas, as cenas que tinham falhas foram reexecutadas e mais três mutantes morreram. `sem-cobertura` e `sem-perna-tarifa` não rodaram, porque a regra-alvo não terminou na cena original. O job de `market.conf` chegou ao limite global de tempo. `market-pendentes.conf` repetiu as regras que não terminaram, e `market-atomicidade.conf` repetiu `acceptIsAtomic` com a configuração do mutante `sem-perna-tarifa`. Resultados por regra, links dos relatórios e limitações estão nas rodadas [Prover-1](../../docs/reviews/round-prover-1.md) e [Prover-2](../../docs/reviews/round-prover-2.md). Cobrança zero no Prover clássico e aprovação escrita do usuário para a configuração e o commit continuam sendo pré-condições de cada chamada. AutoProver, AutoFuzzer e AI Auditor ficam fora do roteiro. [Matriz de evidências](../matriz-evidencias.md) · [README Certora](README.md)

## Checklist antes de cada submissão

1. **Cobrança.** No painel da conta Certora, confirmar que o plano ativo é gratuito ou acadêmico para o Prover clássico, sem cobrança por execução nem por minuto, e que o produto acionado não é o AutoProver. Registrar a captura da tela de plano e a data. Se houver qualquer cobrança, parar.
2. **Cota.** Registrar o limite de execuções e de tempo do plano. Seis cenas usam a cota antes de qualquer mutante.
3. **Aprovação explícita.** Obter aprovação escrita do usuário para uma configuração e um commit. Guardar a aprovação e a evidência de cobrança zero fora do repositório e fornecer `-ApprovalFile` junto com `-Confirm`.
4. **Chave.** `CERTORAKEY` vem do ambiente do processo, digitada pelo usuário. A chave não entra em prompts, arquivos, logs nem no repositório.
5. **Compatibilidade.** Rodar `powershell.exe -NoProfile -File verification/certora/check-local.ps1` no mesmo commit e confirmar 14/14, CLI 8.20.3, solc 0.8.28, JDK 21 e OpenZeppelin 5.6.1. O servidor pode exigir versão de CLI mais nova; nesse caso, parar e revisar o adaptador `support/windows/sitecustomize.py` antes de atualizar.
6. **Fontes enviados.** A submissão envia `contracts/src`, os harnesses e os specs. Confirmar que nada privado está nesses caminhos (`node scripts/check-secrets.mjs` com saída 0).
7. **Registro.** Para cada execução, guardar o link do relatório, o commit, a versão do Prover, os resultados por regra (`verificada-prover`, `contraexemplo`, `timeout`), o resultado de cada `satisfy` e das checagens de sanidade (`rule_sanity`). Só então atualizar a matriz.

## Registro consultado pelo script

Crie um JSON por configuração depois de cumprir as pré-checagens. Use o SHA completo de `HEAD` e referências às evidências reais. Este exemplo ilustra os campos.

```json
{
  "configuration": "currency.conf",
  "commit": "<SHA completo do commit aprovado>",
  "product": "Certora Prover classico",
  "noCharge": true,
  "billingEvidence": "<referência à captura do plano, com data e verificação da cota>",
  "writtenApproval": "<referência à aprovação escrita desta configuração e commit>"
}
```

O script exige os campos, que `noCharge` seja o booleano `true`, que a configuração e o commit coincidam e que `contracts/src` e `verification/certora` correspondam ao commit aprovado. A confirmação do plano e da cota, a autenticidade das referências, a ordem, as pré-checagens locais e o arquivamento continuam sob responsabilidade de quem autoriza e opera a submissão. O script valida o registro local e usa a configuração fornecida e as opções do CLI.

## Ordem

Comandos na raiz do repositório, uma configuração por chamada. Antes de cada linha, defina `$approval` com o caminho do registro daquela configuração.

| # | Configuração | Por que nesta posição | Comando |
|---|---|---|---|
| 1 | `currency.conf` | Lastro no instante da emissão, rotação de oráculo, resgate em déficit e base `CompliantToken.spec`. | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config currency.conf -ApprovalFile $approval` |
| 2 | `share.conf` | Conservação, guardas de movimentação, carência, teto, allowance e AccessControl na cota. | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config share.conf -ApprovalFile $approval` |
| 3 | `market.conf` | Compromissos de termos, tarifa, consumo único e ausência de custódia com tokens reais. | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config market.conf -ApprovalFile $approval` |
| 4 | `settlement.conf` | Rollback de falhas tardias e recusa do ativo não conforme (SEC-1). | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config settlement.conf -ApprovalFile $approval` |
| 5 | `oracle.conf` | Sequência, replay e domínio EIP-712 sob o summary ECDSA. | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config oracle.conf -ApprovalFile $approval` |
| 6 | `identity.conf` | Emissão, revogação, validade máxima e exclusão permanente. | `powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config identity.conf -ApprovalFile $approval` |

Se a cota acabar antes do fim, parar e registrar as configurações restantes como `não executada`.

## Mutantes depois das cenas

Uma regra só conta como controle negativo efetivo quando o Prover a **verifica** na cena original e a **viola** no mutante. Ordem sugerida, pelo mesmo critério de valor: `mutantes/sem-cobertura`, `mutantes/sem-teto`, `mutantes/sem-carencia`, `mutantes/sem-debito-allowance`, `mutantes/motivo-trocado`, `mutantes/sem-perna-tarifa`, `mutantes/replay-oraculo`, `mutantes/sem-validade-maxima`.

```powershell
powershell.exe -NoProfile -File verification/certora/run-cloud.ps1 -Confirm -Config mutantes/sem-cobertura/mutant.conf -ApprovalFile $approval
```

As regras esperadas para cada mutante estão na tabela de [README.md](README.md#matriz-de-mutantes). A tabela de mortes atual, em Z3 e na suíte Solidity, está na [matriz](../matriz-evidencias.md#controles-negativos-mutantes).

## Leitura dos resultados

- `verificada-prover` exige a regra verde **e** a sanidade sem vacuidade. Uma regra verde com `satisfy` inalcançável ou sanidade vazia é vacuidade, não prova.
- Um "Unwinding condition in a loop" sem `optimistic_loop` ou uma falha de hash de `bytes` de tamanho simbólico fica registrado como `inconclusiva`. Não é contraexemplo da propriedade nem prova.
- Um `timeout` fica registrado como `timeout`, sem reinterpretação. Ajustes de `loop_iter`, `optimistic_loop` ou summaries mudam as hipóteses e exigem nova linha na matriz.
- Um `contraexemplo` vem com a testemunha do Prover e a identificação do modelo e da versão.
