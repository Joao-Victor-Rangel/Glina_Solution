# Certora CVL

**Não executado. Acesso ao Certora Prover pendente.** Os arquivos CVL também aguardam a primeira checagem de tipos pelo Prover. Seu status é *especificado*.

Quando o acesso estiver disponível, usar um Certora CLI compatível com CVL 2, Java e `solc` 0.8.28 no PATH. Configurar `CERTORAKEY` fora do repositório. A partir da raiz, com as dependências Solidity disponíveis localmente:

```powershell
Set-Location verification/certora
certoraRun share.conf
certoraRun currency.conf
certoraRun currency-reserve.conf
certoraRun identity.conf
certoraRun oracle.conf
certoraRun market.conf
```

| Configuração | Obrigações |
|---|---|
| `share.conf`, `currency.conf` | Soma de todos os saldos via ghost e hooks de storage ERC-20. Emissão líquida e deltas das chamadas nominais, pré-validação em transferências, trava ativa, autorização, jurisdição, pausa, teto e governança. |
| `currency-reserve.conf` | Lastro recalculado da fotografia e dos resgates, validade temporal, equivalência com a pré-validação para emissor autorizado e prazo representável, contador de resgates e governança do lastro. |
| `identity.conf`, `oracle.conf` | Autorização do registrador e da revogação de atestado. Validade temporal, sequência e replay da mesma atestação. |
| `market.conf` | Limite nominal, `maxFee`, captura de termos, deltas em sucesso, rollback dos saldos e allowances observados, estabilidade da ordem, replay e governança. |

O scene do mercado usa duas instâncias distintas da implementação de moeda, com o mesmo registro de identidade. Os dispatchers se limitam aos contratos do scene. A regra de lastro usa o oráculo concreto ligado ao token. O caso sem oráculo e a troca entre oráculos ficam nos testes Solidity. Testes de token com reverts e tokens com ganchos ficam na campanha Hardhat.

Na primeira execução, conferir o vínculo de imutáveis e dos slots herdados, os tipos qualificados de structs e enums e os dispatchers no relatório. Para cada regra, registrar versão do CLI e do compilador, URL, resultado e tempo. Verificar os `satisfy` de sucesso e falha antes de interpretar regras com precondições. A soma ghost depende de observar todas as escritas em `_balances`. Evitar adicionar resumos de chamadas que assumam os deltas que a regra pretende verificar.

Recuperação ECDSA, consenso, custódia externa, privacidade semântica e completude dos eventos ficam fora das obrigações CVL executáveis. Os testes Solidity existentes cobrem exemplos de domínio, assinatura, eventos e papéis.
