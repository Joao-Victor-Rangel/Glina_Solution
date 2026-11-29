"""API de consulta para as explicações dos contratos e o exemplo econômico."""

import json
from decimal import Decimal, DecimalException, localcontext
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from glina_econ.pricing import CanalDireto, quote
from glina_econ.quote_example import exemplo_6_1
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator
from pydantic_core import PydanticCustomError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import agente, negociacao
from .cadeia import Cadeia, FalhaCadeia
from .explicacoes import (
    ERROS,
    MAX_RETORNO_HEX,
    MOTIVOS,
    EntradaInvalida,
    Explicacao,
    explicar_erro,
    explicar_motivo,
    explicar_retorno,
)


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


NomeCodigo = Annotated[StrictStr, Field(min_length=1, max_length=80)]
RetornoHex = Annotated[StrictStr, Field(max_length=MAX_RETORNO_HEX)]


class PedidoExplicacao(Entrada):
    reason: NomeCodigo | StrictInt | None = None
    error: NomeCodigo | None = None
    revert_data: RetornoHex | None = None

    @model_validator(mode="after")
    def uma_forma_de_consulta(self):
        if len(self.model_fields_set) != 1 or all(
            campo is None for campo in (self.reason, self.error, self.revert_data)
        ):
            raise PydanticCustomError(
                "consulta_unica", "Informe exatamente um campo entre reason, error e revert_data."
            )
        return self


Numero = Annotated[Decimal, Field(allow_inf_nan=False, max_digits=24, decimal_places=12)]
Positivo = Annotated[Numero, Field(gt=0)]
NaoNegativo = Annotated[Numero, Field(ge=0)]
Fracao = Annotated[NaoNegativo, Field(lt=1)]
Moeda = Annotated[StrictStr, Field(pattern=r"^[A-Z]{3}$")]


class CotacaoExemplo(Entrada):
    exemplo: StrictBool

    @model_validator(mode="after")
    def pedir_exemplo(self):
        if self.exemplo is not True:
            raise PydanticCustomError("exemplo_verdadeiro", "Use exemplo igual a true para consultar o exemplo.")
        return self


class CotacaoEntrada(Entrada):
    Q: Positivo
    x: Positivo
    P: Positivo
    F: NaoNegativo
    delta: Fracao = Decimal(0)
    preco_compra: Positivo | None = None
    preco_recompra: Positivo | None = None
    s_b: NaoNegativo | None = None
    s_v: Fracao | None = None
    custos_variaveis: NaoNegativo | None = None
    margem_primaria_perdida: Numero | None = None
    receita_novos_clientes: NaoNegativo | None = None
    reserva_comprador: Numero | None = None
    reserva_vendedor: Numero | None = None
    moeda: Moeda = "EUR"

    @model_validator(mode="after")
    def conferir_canal_direto(self):
        precos = self.preco_compra, self.preco_recompra
        spreads = self.s_b, self.s_v
        if all(preco is not None for preco in precos) and all(spread is None for spread in spreads):
            if self.preco_compra < self.x or self.preco_recompra > self.x:
                raise PydanticCustomError(
                    "precos_fora_da_referencia",
                    "O preço de compra deve ser igual ou superior a x e o de recompra, igual ou inferior a x.",
                )
        elif not (all(spread is not None for spread in spreads) and all(preco is None for preco in precos)):
            raise PydanticCustomError(
                "forma_do_canal",
                "Informe o par preco_compra e preco_recompra ou o par s_b e s_v.",
            )
        return self

    def canal_direto(self) -> CanalDireto:
        if self.preco_compra is not None:
            return CanalDireto.de_precos(self.x, self.preco_compra, self.preco_recompra, self.delta)
        return CanalDireto.de_spreads(self.x, self.s_b, self.s_v, self.delta)


class PedidoAgente(Entrada):
    objetivo: Annotated[StrictStr, Field(min_length=3, max_length=agente.MAX_OBJETIVO)]
    carteira: Annotated[StrictStr, Field(pattern=r"^0x[0-9a-fA-F]{40}$")] | None = None


Carteira = Annotated[StrictStr, Field(pattern=r"^0x[0-9a-fA-F]{40}$")]
Centavos = Annotated[StrictInt, Field(ge=1_000, le=10_000_000_000)]


class PedidoNegociacao(Entrada):
    moeda: Literal["EUR", "USD", "GBP"] = "EUR"
    unidades: Annotated[StrictInt, Field(ge=1, le=100_000)] = 100
    teto_comprador_centavos: Centavos | None = None
    piso_vendedor_centavos: Centavos | None = None
    estilo_comprador: Literal["firme", "equilibrado", "flexivel"] = "equilibrado"
    estilo_vendedor: Literal["firme", "equilibrado", "flexivel"] = "equilibrado"
    carteira_comprador: Carteira | None = None
    carteira_vendedor: Carteira | None = None

    @model_validator(mode="after")
    def carteiras_distintas(self):
        if (self.carteira_comprador and self.carteira_vendedor
                and self.carteira_comprador.lower() == self.carteira_vendedor.lower()):
            raise PydanticCustomError("mesma_carteira", "Comprador e vendedor precisam de carteiras diferentes.")
        return self


class LinhaCotacao(BaseModel):
    chave: str
    descricao: str
    formula: str
    substituicao: str
    valor: str | None
    valor_formatado: str
    unidade: str


class MemoriaCotacao(BaseModel):
    linhas: list[LinhaCotacao]
    resultados: dict[str, str | None]
    avisos: list[str]


class Catalogo(BaseModel):
    motivos: list[Explicacao]
    erros: list[Explicacao]


class DetalheFalha(BaseModel):
    codigo: str
    mensagem: str


class RespostaFalha(BaseModel):
    detail: DetalheFalha


app = FastAPI(title="Glina Nexus — API de consulta")
_RESPOSTAS_DE_CONSULTA = {422: {"model": RespostaFalha, "description": "Consulta inválida"}}


def _falha(codigo: str, mensagem: str, status: int = 422, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"detail": {"codigo": codigo, "mensagem": mensagem}},
        headers=headers,
    )


@app.exception_handler(EntradaInvalida)
async def entrada_invalida(_pedido: Request, erro: EntradaInvalida) -> JSONResponse:
    return _falha(erro.codigo, str(erro))


_CAMPOS = (PedidoExplicacao.model_fields.keys() | CotacaoEntrada.model_fields.keys()
           | PedidoAgente.model_fields.keys() | PedidoNegociacao.model_fields.keys() | {"exemplo"})
_ERROS_DE_MODELO = {"consulta_unica", "exemplo_verdadeiro", "precos_fora_da_referencia", "forma_do_canal",
                    "mesma_carteira"}
_MENSAGENS_DE_CAMPO = {
    "missing": "Campo obrigatório",
    "decimal_type": "Informe um número decimal",
    "decimal_parsing": "Informe um número decimal com ponto como separador",
    "finite_number": "Informe um número finito",
    "decimal_max_digits": "Use no máximo 24 dígitos",
    "decimal_max_places": "Use no máximo 12 casas decimais",
    "decimal_whole_digits": "Use no máximo 12 dígitos antes do ponto decimal",
    "greater_than": "Informe um valor maior que zero",
    "greater_than_equal": "Informe um valor igual ou maior que zero",
    "less_than": "Informe um valor menor que um",
    "string_pattern_mismatch": "Informe três letras maiúsculas para a moeda",
    "string_too_long": "O texto ultrapassa o tamanho permitido",
    "string_too_short": "Preencha o campo",
}


@app.exception_handler(RequestValidationError)
async def esquema_invalido(pedido: Request, erro: RequestValidationError) -> JSONResponse:
    detalhes = erro.errors()
    if any(d["type"] == "json_invalid" for d in detalhes):
        return _falha("ENTRADA_INVALIDA", "Envie um JSON válido.")
    if pedido.url.path == "/quote" and isinstance(erro.body, dict):
        modelo = "CotacaoExemplo" if "exemplo" in erro.body else "CotacaoEntrada"
        detalhes = [d for d in detalhes if modelo in d["loc"]] or detalhes
    mensagens = []
    for detalhe in detalhes:
        tipo = detalhe["type"]
        campo = next((parte for parte in reversed(detalhe["loc"]) if parte in _CAMPOS), None)
        if tipo == "extra_forbidden":
            mensagens.append("Há campos que não são aceitos nesta consulta.")
        elif tipo in _ERROS_DE_MODELO:
            mensagens.append(detalhe["msg"])
        elif str(campo).startswith("carteira") and tipo == "string_pattern_mismatch":
            mensagens.append("Informe a carteira como endereço 0x com 40 dígitos hexadecimais.")
        elif campo:
            mensagem = _MENSAGENS_DE_CAMPO.get(tipo, "Confira o tipo do valor")
            mensagens.append(f"{mensagem} no campo {campo}.")
        else:
            mensagens.append("Envie um objeto JSON com os campos da consulta.")
    return _falha("ENTRADA_INVALIDA", " ".join(dict.fromkeys(mensagens)))


@app.exception_handler(StarletteHTTPException)
async def falha_http(_pedido: Request, erro: StarletteHTTPException) -> JSONResponse:
    codigo, mensagem = {
        404: ("ROTA_DESCONHECIDA", "A rota solicitada não existe."),
        405: ("METODO_INVALIDO", "O método solicitado não é aceito nesta rota."),
    }.get(erro.status_code, ("FALHA_HTTP", "A solicitação não pôde ser atendida."))
    return _falha(codigo, mensagem, erro.status_code, erro.headers)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/explain", responses=_RESPOSTAS_DE_CONSULTA)
def explain(pedido: PedidoExplicacao) -> Explicacao:
    if pedido.reason is not None:
        return explicar_motivo(pedido.reason)
    if pedido.error is not None:
        return explicar_erro(pedido.error)
    return explicar_retorno(pedido.revert_data)


@app.post("/quote", response_model=MemoriaCotacao, responses=_RESPOSTAS_DE_CONSULTA)
def cotacao(pedido: CotacaoExemplo | CotacaoEntrada) -> dict:
    try:
        # A memória também formata valores e calcula diferenças fora do contexto interno do motor.
        with localcontext(prec=50):
            if isinstance(pedido, CotacaoExemplo):
                canal, Q, P, F = exemplo_6_1()
                return quote(Q, canal, P, F).para_dict()
            return quote(
                pedido.Q, pedido.canal_direto(), pedido.P, pedido.F,
                custos_variaveis=pedido.custos_variaveis,
                margem_primaria_perdida=pedido.margem_primaria_perdida,
                receita_novos_clientes=pedido.receita_novos_clientes,
                reserva_comprador=pedido.reserva_comprador,
                reserva_vendedor=pedido.reserva_vendedor,
                moeda=pedido.moeda,
            ).para_dict()
    except (ValueError, DecimalException) as erro:
        raise EntradaInvalida(
            "ENTRADA_INVALIDA", "Não foi possível calcular a cotação. Confira os valores informados."
        ) from erro


_estado_agente: dict = {}


def obter_cadeia() -> Cadeia:
    if "cadeia" not in _estado_agente:
        _estado_agente["cadeia"] = Cadeia()
    return _estado_agente["cadeia"]


def obter_modelo():
    if "modelo" not in _estado_agente:
        _estado_agente["modelo"] = agente.ModeloOpenAI.do_ambiente()
    return _estado_agente["modelo"]


def obter_limites() -> agente.Limites:
    if "limites" not in _estado_agente:
        _estado_agente["limites"] = agente.Limites.do_ambiente()
    return _estado_agente["limites"]


def _cliente(pedido: Request) -> str:
    # A borda da Railway acrescenta o IP real ao fim do X-Forwarded-For; valores anteriores
    # podem ter vindo do próprio cliente.
    encaminhado = pedido.headers.get("x-forwarded-for", "")
    if encaminhado.strip():
        return encaminhado.split(",")[-1].strip()[:64]
    return pedido.client.host if pedido.client else "desconhecido"


@app.post("/agente/proposta", responses=_RESPOSTAS_DE_CONSULTA)
def agente_proposta(entrada: PedidoAgente, pedido: Request):
    limites = obter_limites()
    recusa = limites.admitir(_cliente(pedido))
    if recusa:
        return _falha("LIMITE_DE_USO", recusa, 429, {"Retry-After": "60"})
    try:
        return agente.propor(entrada.objetivo, entrada.carteira, obter_cadeia(), obter_modelo(), limites)
    except FalhaCadeia:
        return _falha("REDE_INDISPONIVEL", "Não foi possível ler a Sepolia agora. Tente de novo.", 503)


@app.post("/agente/negociacao", responses=_RESPOSTAS_DE_CONSULTA)
def agente_negociacao(entrada: PedidoNegociacao, pedido: Request):
    """Dois agentes negociam; a resposta é NDJSON (mesa, um evento por lance, resultado)."""
    limites = obter_limites()
    recusa = limites.admitir(_cliente(pedido))
    if recusa:
        return _falha("LIMITE_DE_USO", recusa, 429, {"Retry-After": "60"})
    cadeia = obter_cadeia()
    try:
        estado, abertas = cadeia.ofertas_abertas(entrada.moeda)
    except FalhaCadeia:
        return _falha("REDE_INDISPONIVEL", "Não foi possível ler a Sepolia agora. Tente de novo.", 503)
    compra, recompra = agente.CANAL_DIRETO[entrada.moeda]
    mesa = negociacao.Mesa(
        entrada.moeda, entrada.unidades, estado["fee_bps"],
        entrada.teto_comprador_centavos or entrada.unidades * compra,
        entrada.piso_vendedor_centavos or entrada.unidades * recompra,
        entrada.estilo_comprador, entrada.estilo_vendedor)
    eventos = negociacao.negociar(
        mesa, obter_modelo(), limites, cadeia, estado, abertas,
        entrada.carteira_vendedor.lower() if entrada.carteira_vendedor else None,
        entrada.carteira_comprador.lower() if entrada.carteira_comprador else None)
    linhas = (json.dumps(evento, ensure_ascii=False) + "\n" for evento in eventos)
    return StreamingResponse(linhas, media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/agente/status")
def agente_status() -> dict:
    limites = obter_limites()
    return {"ia_configurada": obter_modelo() is not None, "com_orcamento": limites.tem_orcamento(),
            "ferramentas": list(agente.FERRAMENTAS_LEITURA), "aviso": agente.AVISO,
            "negociacao": {"lances_maximos": negociacao.LANCES_VENDEDOR + negociacao.LANCES_COMPRADOR,
                           "estilos": list(negociacao.ESTILOS), "aviso": negociacao.AVISO}}


@app.get("/policies/catalogo")
def catalogo() -> Catalogo:
    return Catalogo(motivos=list(MOTIVOS.values()), erros=list(ERROS.values()))
