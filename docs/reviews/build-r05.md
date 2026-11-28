# Implementação R05 — explicações, privacidade e API

## Arquivos

| Arquivo | Entrega |
|---|---|
| `apps/api/glina_api/explicacoes.py` | Catálogo em português, leitura das declarações Solidity, seletores Keccak-256 e decodificação dos argumentos. |
| `apps/api/glina_api/main.py` | Quatro endpoints FastAPI, esquemas Pydantic, respostas de erro em português e integração com `glina_econ`. |
| `apps/api/glina_api/__init__.py`, `apps/api/pytest.ini` | Pacote da API e caminho de importação do motor nos testes. |
| `apps/api/tests/test_explicacoes.py`, `apps/api/tests/test_api.py` | Completude do catálogo, vetores ABI com seletores fixos, privacidade, validação e integração HTTP em memória. |
| `apps/api/README.md` | Execução com Uvicorn e pytest, exemplos de pedidos, unidades e limites. |
| `docs/privacidade-onchain.md` | Inventário do estado e dos eventos, inferências possíveis e medidas de minimização. |

## Decisões de implementação

- O catálogo tem 16 motivos de pré-validação e 49 nomes de erro distintos. Os índices de `Reason` seguem a ordem do Solidity. `InvalidAddress()` e `InvalidExpiry(uint64)` correspondem, cada um, a uma assinatura usada em mais de um contrato. Como o seletor é o mesmo em cada caso, a mensagem atende a todos os contextos.
- A API calcula os seletores das declarações na inicialização. Um catálogo divergente, uma declaração incompatível ou um tipo sem suporte interrompe a inicialização. O decodificador valida tamanho, preenchimento de endereços, largura dos inteiros e intervalo das enumerações. Os argumentos internos são posicionais porque os nomes dos parâmetros não fazem parte da assinatura e podem variar entre contratos.
- `/explain` devolve os seis campos do catálogo. Mensagens de falha não incluem argumentos, dados recebidos, nem o motivo interno ou a transferência de `SettlementBlocked`. O pedido não autentica propriedade de carteira, então a mesma regra vale para qualquer chamador. O código `Reason` enviado expressamente pelo cliente continua disponível na resposta.
- `/quote` usa `CanalDireto`, `quote`, `para_dict` e a função do exemplo 6.1 de `glina_econ`. Os resultados financeiros chegam como texto decimal. A tarifa bruta e a margem incremental são campos distintos. O preço e a tarifa da simulação são entradas, e a liquidação segue a regra do contrato.
- O serviço opera sobre fontes locais e dados da solicitação. A assinatura e a execução cabem à carteira e ao contrato. Nenhuma rota consulta a rede, persiste chaves ou altera política.

## Comandos e resultados

O primeiro comando `.\.venv\Scripts\python -m pytest` falhou antes de coletar testes com `No Python at` para o caminho do alias Microsoft Store anotado no `pyvenv.cfg`. O Python 3.12.10 estava instalado e seus arquivos estavam legíveis. Usei uma cópia local do executável, das DLLs e da biblioteca padrão em `apps/api/.venv/_python312`. O `pyvenv.cfg` aponta para essa cópia e o original está em `pyvenv.cfg.r05-original`. O ajuste está na `.venv` ignorada pelo Git e reutiliza os pacotes instalados, sem download.

Comandos em `apps/api`.

```powershell
.\.venv\Scripts\python -VV
.\.venv\Scripts\python -m pytest
```

Versão observada.

```text
Python 3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]
```

Saída integral do pytest da API.

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\Joao Victor\.openclaw\glina-r05\apps\api
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0
collected 60 items

tests\test_api.py ........................................               [ 66%]
tests\test_explicacoes.py ....................                           [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\Joao Victor\.openclaw\glina-r05\apps\api\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 60 passed, 1 warning in 2.39s ========================
```

Conferência independente das afirmações do exemplo no teste econômico original, executada a partir de `apps/api`.

```powershell
.\.venv\Scripts\python -m pytest -p no:cacheprovider ..\..\economics\tests\test_pricing.py
```

```text
...............................                                          [100%]
31 passed in 0.20s
```

Importação pelo Uvicorn e geração do OpenAPI, em memória e sem abrir uma porta.

```powershell
$env:PYTHONPATH=(Resolve-Path '..\..\economics').Path
@'
from uvicorn.importer import import_from_string
app = import_from_string("glina_api.main:app")
spec = app.openapi()
print("Rotas:", ", ".join(sorted(spec["paths"])))
for path in ("/explain", "/quote"):
    resposta = spec["paths"][path]["post"]["responses"]["422"]
    print(path, resposta["content"]["application/json"]["schema"]["$ref"])
'@ | .\.venv\Scripts\python -
```

```text
Rotas: /explain, /health, /policies/catalogo, /quote
/explain #/components/schemas/RespostaFalha
/quote #/components/schemas/RespostaFalha
```

Um script local cruzou as declarações de estado e eventos de cada Solidity com os nomes no inventário. A extração cobre os arquivos do projeto. O inventário das bases identifica a versão 5.6.1 declarada no lockfile. O pacote OpenZeppelin não estava instalado neste checkout e o cache local não estava acessível para conferir suas fontes.

```text
CompliantToken.sol: 11 declaracoes de estado/constantes, 5 eventos
IdentityRegistry.sol: 3 declaracoes de estado/constantes, 2 eventos
ReserveOracle.sol: 6 declaracoes de estado/constantes, 4 eventos
RestrictedShare.sol: 0 declaracoes de estado/constantes, 0 eventos
SecondaryMarket.sol: 15 declaracoes de estado/constantes, 10 eventos
TokenizedCurrency.sol: 7 declaracoes de estado/constantes, 2 eventos
```

`git diff --exit-code HEAD -- contracts economics` retornou código 0 sem diferenças. `git check-ignore apps/api/.venv/pyvenv.cfg apps/api/.venv/_python312/python.exe` confirmou os dois caminhos como ignorados. Não houve commit, push ou troca de branch.

## Limitações e contraexemplo reproduzido

- A decodificação cobre as declarações estáticas dos contratos do projeto. Erros de bibliotecas herdadas e falhas padrão da EVM ficam fora do catálogo. A explicação é informativa e não comprova que o código recebido veio de uma transação autêntica.
- O inventário registra exposição pelo código. A rodada não incluiu implantação ou consulta à testnet. A interface que consumir a API deve evitar mostrar os dados brutos que o provedor de carteira devolver.
- O motor econômico limita a exibição do preço por unidade a 10 casas decimais, mesmo quando calcula com mais casas. Para uma quantidade suficientemente grande, a substituição formatada não reproduz o total em centavos. A API preserva os valores e a memória devolvidos pelo motor. O contraexemplo abaixo foi executado em `apps/api`, após configurar `PYTHONPATH` conforme o README.

```powershell
@'
from glina_econ.pricing import CanalDireto, quote
memoria = quote(10000000000, CanalDireto.de_precos(1, 1, 1), "1.00000000001", 0).para_dict()
principal = next(linha for linha in memoria["linhas"] if linha["chave"] == "QP")
print(f"QP = {principal['substituicao']} -> {principal['valor']} BRL")
'@ | .\.venv\Scripts\python -
```

```text
QP = 10.000.000.000 × 1,00 -> 10000000000.10 BRL
```

## Pontos para decisão humana

- Confirmar a política de demonstração para grupos e prazos de credenciais. Ambos ficam públicos e podem ser correlacionados com o histórico de carteiras. A mitigação do MVP usa dados fictícios e mantém fora da rede a relação com identidades.
- Decidir com o responsável pelo motor econômico se a interface deve mostrar a precisão integral nas linhas de substituição em uma rodada futura. O campo `valor` mantém o decimal do cálculo no contraexemplo.
- Rever na integração com a interface se a mensagem genérica de liquidação é suficiente para orientar o usuário. Uma versão que cite parâmetros próprios precisará estabelecer a titularidade da carteira e o papel na operação.

O Codex implementou as alterações e executou as verificações locais. A revisão adversarial do Claude é uma etapa posterior. A implementação reaproveita `glina_econ` e usa FastAPI, Pydantic, Uvicorn, PyCryptodome e pytest com os pacotes presentes na `.venv`.
