"""Mensagens públicas e decodificação local das falhas dos contratos."""

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from Crypto.Hash import keccak


Responsavel = Literal["investidor", "gestor", "emissor", "custodiante", "sistema"]
Severidade = Literal["info", "aviso", "bloqueio"]


@dataclass(frozen=True)
class Explicacao:
    codigo: str
    titulo: str
    explicacao: str
    acao_sugerida: str
    quem_resolve: Responsavel
    severidade: Severidade = "bloqueio"


def _catalogo(entradas):
    catalogo = {}
    for entrada in entradas:
        if entrada.codigo in catalogo:
            raise RuntimeError(f"Entrada duplicada no catálogo: {entrada.codigo}")
        catalogo[entrada.codigo] = entrada
    return catalogo


MOTIVOS = _catalogo([
    Explicacao("OK", "Verificação aprovada",
              "A operação passou pelas regras consultadas neste momento.",
              "Confira os detalhes antes de confirmar na sua carteira.", "investidor", "info"),
    Explicacao("PAUSED", "Ativo temporariamente pausado",
              "O ativo está com as movimentações desta operação suspensas.",
              "Consulte o gestor sobre a retomada.", "gestor"),
    Explicacao("SENDER_NOT_APPROVED", "Envio indisponível para esta carteira",
              "A carteira de envio não está habilitada para movimentar este ativo.",
              "Se a carteira for sua, consulte o gestor sobre a habilitação.", "gestor"),
    Explicacao("RECIPIENT_NOT_APPROVED", "Recebimento indisponível",
              "O destinatário não está habilitado para receber este ativo.",
              "Confirme com o destinatário se ele dispõe de uma carteira habilitada para receber.", "investidor"),
    Explicacao("SENDER_JURISDICTION", "Envio fora das regras do ativo",
              "As regras deste ativo não permitem o envio pela carteira indicada.",
              "Se a carteira for sua, consulte o gestor sobre os requisitos de envio.", "gestor"),
    Explicacao("RECIPIENT_JURISDICTION", "Recebimento indisponível",
              "O destinatário não pode receber este ativo nesta operação.",
              "Confirme com o destinatário se ele dispõe de uma carteira habilitada para receber.", "investidor"),
    Explicacao("LOCKUP_ACTIVE", "Parte do saldo está em carência",
              "A quantidade solicitada ultrapassa o saldo que já pode ser movimentado.",
              "Se a carteira de envio for sua, confira o saldo liberado e ajuste a quantidade ou aguarde.",
              "investidor"),
    Explicacao("CONCENTRATION_EXCEEDED", "Limite de recebimento",
              "A quantidade ultrapassaria o limite de saldo permitido para esta operação.",
              "Tente uma quantidade menor ou consulte as regras do ativo.", "investidor"),
    Explicacao("INSUFFICIENT_BALANCE", "Saldo insuficiente para a operação",
              "A quantidade solicitada excede o saldo disponível para esta operação.",
              "Se a carteira de envio for sua, confira o saldo e ajuste a quantidade.", "investidor"),
    Explicacao("INVALID_ADDRESS", "Endereço inválido",
              "Um endereço informado não pode ser usado nesta operação.",
              "Confira o endereço exigido para a operação.", "investidor"),
    Explicacao("ZERO_ISSUE", "Quantidade de emissão zerada",
              "A emissão precisa de uma quantidade maior que zero.",
              "Informe uma quantidade positiva.", "emissor"),
    Explicacao("SUPPLY_LIMIT", "Limite total de emissão",
              "A emissão ultrapassaria o maior total de unidades que o ativo pode registrar.",
              "Revise a quantidade a emitir.", "emissor"),
    Explicacao("INSUFFICIENT_ALLOWANCE", "Permissão de movimentação insuficiente",
              "A permissão para movimentar o ativo não cobre a quantidade da operação.",
              "Se a carteira de envio for sua, confira a permissão para o operador e o valor da operação.",
              "investidor"),
    Explicacao("RESERVE_NOT_CONFIGURED", "Consulta de lastro indisponível",
              "A emissão está bloqueada até que o ativo tenha uma fonte de informação sobre o lastro.",
              "Peça ao gestor que configure o serviço de consulta de lastro.", "gestor"),
    Explicacao("RESERVE_STALE", "Comprovação de lastro sem validade",
              "A emissão exige uma comprovação de lastro vigente.",
              "Peça ao custodiante que publique uma comprovação válida.", "custodiante"),
    Explicacao("INSUFFICIENT_COVERAGE", "Lastro insuficiente para a emissão",
              "A reserva disponível não cobre o total exigido após a emissão solicitada.",
              "Peça ao custodiante que confira a reserva antes de solicitar nova emissão.", "custodiante"),
])


_ERROS_COM_MOTIVO = {
    "TokenPaused": "PAUSED",
    "LockupActive": "LOCKUP_ACTIVE",
    "ConcentrationExceeded": "CONCENTRATION_EXCEEDED",
    "InsufficientBalance": "INSUFFICIENT_BALANCE",
    "InvalidAddress": "INVALID_ADDRESS",
    "ZeroIssue": "ZERO_ISSUE",
    "SupplyLimit": "SUPPLY_LIMIT",
    "ReserveNotConfigured": "RESERVE_NOT_CONFIGURED",
    "ReserveStale": "RESERVE_STALE",
    "InsufficientCoverage": "INSUFFICIENT_COVERAGE",
}

ERROS = _catalogo([
    *(replace(MOTIVOS[motivo], codigo=codigo) for codigo, motivo in _ERROS_COM_MOTIVO.items()),
    Explicacao("WalletNotApproved", "Carteira sem habilitação para a operação",
              "Uma das carteiras envolvidas não está habilitada para esta operação.",
              "Confira a habilitação da sua própria carteira ou consulte o gestor.", "gestor"),
    Explicacao("JurisdictionDenied", "Operação fora das regras do ativo",
              "As regras deste ativo não permitem a operação entre as carteiras indicadas.",
              "Consulte as regras do ativo e os requisitos para sua própria carteira.", "gestor"),
    Explicacao("InvalidPolicy", "Regra do ativo inválida",
              "A configuração exige pelo menos um grupo permitido e carência de até 730 dias.",
              "Revise o grupo permitido e a duração da carência.", "gestor"),
    Explicacao("InvalidWallet", "Carteira inválida",
              "O registro precisa de um endereço de carteira válido.",
              "Confira o endereço a registrar.", "gestor"),
    Explicacao("WalletPermanentlyExcludedFromIdentity", "Endereço reservado sem credencial",
              "O registro impede a emissão de credenciais para este endereço.",
              "Confira o endereço informado e use a carteira elegível da operação.", "gestor"),
    Explicacao("InvalidExpiry", "Prazo inválido",
              "O prazo informado precisa estar no futuro e dentro do limite desta operação.",
              "Ajuste o prazo e confira o limite aplicável na tela da operação.", "investidor"),
    Explicacao("InvalidToken", "Ativo inválido para comprovação de lastro",
              "O endereço informado não aponta para um contrato de ativo.",
              "Confira o endereço da moeda à qual a reserva se refere.", "custodiante"),
    Explicacao("InvalidSignature", "Assinatura da comprovação inválida",
              "A assinatura apresentada não pôde ser lida ou verificada no formato esperado.",
              "Confira a rede, os dados da comprovação e a assinatura antes de reenviar.", "custodiante"),
    Explicacao("UnauthorizedAttestor", "Assinatura sem autorização",
              "A carteira que assinou a comprovação não tem permissão para atestar a reserva.",
              "Peça ao custodiante uma comprovação assinada por uma carteira autorizada.", "custodiante"),
    Explicacao("StaleSequence", "Comprovação já superada",
              "A numeração informada não avança em relação ao último registro do ativo.",
              "Confira a última numeração registrada e prepare uma comprovação atualizada.", "custodiante"),
    Explicacao("SequenceGapTooLarge", "Salto excessivo na numeração",
              "A numeração da comprovação está longe demais do último registro.",
              "Confira o último número registrado e use uma sequência dentro do limite.", "custodiante"),
    Explicacao("FutureRedeemedMark", "Total de resgates incompatível",
              "A comprovação indica mais resgates do que o ativo registrou até o momento.",
              "Refaça o levantamento com o total registrado no instante de referência.", "custodiante"),
    Explicacao("FutureAttestation", "Data da comprovação está no futuro",
              "A data informada é posterior ao horário da rede no momento do envio.",
              "Confira a data de referência da reserva antes de assinar novamente.", "custodiante"),
    Explicacao("NonMonotonicIssuedAt", "Comprovação anterior ao último registro",
              "O levantamento da reserva é anterior ao do último registro deste ativo.",
              "Faça um levantamento atualizado e envie uma nova comprovação.", "custodiante"),
    Explicacao("AttestationExpired", "Comprovação vencida",
              "A comprovação já perdeu a validade no momento do envio.",
              "Emita e envie uma nova comprovação de lastro.", "custodiante"),
    Explicacao("ValidityTooLong", "Validade da comprovação acima do limite",
              "A validade informada ultrapassa os sete dias permitidos a partir do levantamento.",
              "Ajuste o vencimento e assine novamente a comprovação.", "custodiante"),
    Explicacao("InvalidPaymentToken", "Moeda de pagamento inválida",
              "O mercado exige o contrato de BRL fictício do projeto para o pagamento.",
              "Confira o contrato de BRL fictício na configuração do mercado.", "gestor"),
    Explicacao("InvalidAsset", "Ativo incompatível com o mercado",
              "O ativo informado não atende aos requisitos para entrar na lista do mercado.",
              "Confira a moeda e o registro de elegibilidade usados pelo mercado.", "gestor"),
    Explicacao("AssetNotListed", "Ativo fora da lista do mercado",
              "O ativo não está disponível para esta operação no mercado.",
              "Atualize a lista de ativos negociáveis ou consulte o gestor.", "investidor"),
    Explicacao("MarketCredentialNotExcluded", "Mercado ainda não está reservado para liquidação",
              "O endereço do mercado precisa estar excluído permanentemente do registro de elegibilidade.",
              "Confira a configuração do registro antes de habilitar ativos.", "gestor"),
    Explicacao("NonzeroMarketBalance", "Mercado com saldo de ativo",
              "A configuração exige saldo zero do ativo no endereço do mercado.",
              "Concilie o saldo e verifique a configuração com o gestor antes de habilitar o ativo.", "gestor"),
    Explicacao("MarketIsPaused", "Mercado temporariamente pausado",
              "O mercado suspendeu a publicação de ofertas, o envio de propostas e o aceite.",
              "Consulte o gestor sobre a retomada. O cancelamento continua disponível para ordens abertas.",
              "gestor"),
    Explicacao("FeeTooHigh", "Tarifa acima do limite do mercado",
              "A configuração da tarifa ultrapassa o teto de 2% permitido pelo mercado.",
              "Ajuste a porcentagem da tarifa.", "gestor"),
    Explicacao("ZeroQuantity", "Quantidade zerada",
              "A oferta precisa ter uma quantidade maior que zero.",
              "Informe a quantidade que deseja vender.", "investidor"),
    Explicacao("ZeroPrice", "Preço zerado",
              "A oferta precisa ter um preço maior que zero.",
              "Informe o preço mínimo por unidade.", "investidor"),
    Explicacao("AmountTooLarge", "Valor da negociação acima do máximo",
              "O valor total ultrapassa o maior valor que o mercado aceita em uma operação.",
              "Revise a quantidade ou o preço da negociação.", "investidor"),
    Explicacao("UnknownOffer", "Oferta não encontrada",
              "O mercado não encontrou a oferta solicitada.",
              "Atualize a lista e escolha uma oferta disponível.", "investidor"),
    Explicacao("UnknownProposal", "Proposta não encontrada",
              "O mercado não encontrou a proposta solicitada.",
              "Atualize a lista e confira a proposta selecionada.", "investidor"),
    Explicacao("OfferNotOpen", "Oferta indisponível",
              "A oferta não está aberta para esta operação.",
              "Atualize a lista para consultar ofertas abertas.", "investidor"),
    Explicacao("ProposalNotOpen", "Proposta indisponível",
              "A proposta não está aberta para esta operação.",
              "Atualize a lista para consultar propostas disponíveis.", "investidor"),
    Explicacao("NotSeller", "Operação reservada ao vendedor",
              "Somente a carteira que publicou a oferta pode realizar esta ação.",
              "Se a oferta for sua, confira qual carteira está conectada.", "investidor"),
    Explicacao("NotBuyer", "Operação reservada ao comprador",
              "Somente a carteira que enviou a proposta pode realizar esta ação.",
              "Se a proposta for sua, confira qual carteira está conectada.", "investidor"),
    Explicacao("SelfTrade", "Negociação com a mesma carteira",
              "A mesma carteira não pode comprar e vender nesta negociação.",
              "Selecione outra oferta disponível.", "investidor"),
    Explicacao("FeeRecipientIsParty", "Conflito no recebimento da tarifa",
              "O mercado exige que a tarifa seja destinada a uma carteira distinta das partes da negociação.",
              "Peça ao gestor que confira a configuração de recebimento da tarifa.", "gestor"),
    Explicacao("PriceBelowAsk", "Preço abaixo do mínimo da oferta",
              "O preço proposto ficou abaixo do mínimo aceito para esta oferta.",
              "Revise o preço na tela da oferta antes de fazer nova proposta.", "investidor"),
    Explicacao("OfferTermsMismatch", "Dados da oferta divergentes",
              "A oferta registrada não corresponde aos termos usados nesta operação.",
              "Recarregue a oferta e revise os termos antes de confirmar.", "investidor"),
    Explicacao("ProposalTermsMismatch", "Dados da proposta divergentes",
              "A proposta registrada não corresponde aos termos usados nesta operação.",
              "Recarregue a proposta e revise os termos antes de confirmar.", "investidor"),
    Explicacao("FeeAboveMax", "Tarifa acima do limite da proposta",
              "A tarifa atual ultrapassa o limite aceito na proposta.",
              "Confira o custo atualizado e, se houver interesse, peça uma nova proposta.", "investidor"),
    Explicacao("EffectiveFeeTooHigh", "Tarifa arredondada ultrapassa 2%",
              "Em centavos, a tarifa calculada ultrapassa 2% do valor bruto da negociação.",
              "Revise o valor da operação ou consulte a tarifa atualizada.", "investidor"),
    Explicacao("FeeRecipientChanged", "Tesouraria da cotação mudou",
              "O endereço que recebe a tarifa mudou desde a cotação.",
              "Atualize o mercado e confirme a nova tesouraria antes de enviar uma proposta.", "investidor"),
    Explicacao("PolicyVersionChanged", "Regras do ativo foram atualizadas",
              "A versão atual de uma das políticas difere da versão esperada na operação.",
              "Confira as regras vigentes e use uma nova proposta.", "investidor"),
    Explicacao("PolicyHashChanged", "Conteúdo da política mudou",
              "Os parâmetros atuais de uma política diferem daqueles confirmados na operação.",
              "Atualize o mercado e confira as políticas antes de enviar uma nova proposta.", "investidor"),
    Explicacao("SettlementBlocked", "Liquidação bloqueada",
              "Ao menos uma das transferências necessárias não pode ser realizada nas condições atuais.",
              "Confira o saldo, a habilitação e as permissões da sua própria carteira. Se persistir, consulte o gestor.",
              "investidor"),
    Explicacao("LegNotDelivered", "Transferência da negociação não concluída",
              "O mercado não confirmou a entrega exata de um dos valores da negociação e a liquidação foi cancelada.",
              "Consulte o gestor para verificar o funcionamento do ativo antes de tentar novamente.", "sistema"),
    Explicacao("InvalidCoverage", "Exigência de lastro fora do intervalo",
              "A exigência de lastro configurada deve ficar entre 100% e 300%.",
              "Ajuste a porcentagem de cobertura exigida.", "gestor"),
])
ERROS = dict(sorted(ERROS.items()))


class EntradaInvalida(ValueError):
    def __init__(self, codigo: str, mensagem: str):
        super().__init__(mensagem)
        self.codigo = codigo


@dataclass(frozen=True)
class _TipoABI:
    canonico: str
    limite: int | None = None

    def decodificar(self, palavra: bytes) -> int | str:
        numero = int.from_bytes(palavra, "big")
        if self.limite is not None and numero >= self.limite:
            raise EntradaInvalida("DADOS_INVALIDOS", "Um valor da falha está fora do intervalo esperado.")
        if self.canonico == "address":
            return "0x" + palavra[-20:].hex()
        if self.canonico == "bytes32":
            return "0x" + palavra.hex()
        return numero


@dataclass(frozen=True)
class _DeclaracaoErro:
    nome: str
    assinatura: str
    tipos: tuple[_TipoABI, ...]


@dataclass(frozen=True)
class ErroDecodificado:
    nome: str
    assinatura: str
    argumentos: tuple[int | str, ...]


_CONTRATOS = Path(__file__).resolve().parents[3] / "contracts" / "src"


def _ler_declaracoes() -> tuple[tuple[str, ...], dict[bytes, _DeclaracaoErro]]:
    fontes = {
        arquivo.stem: re.sub(r"/\*.*?\*/|//[^\n]*", "", arquivo.read_text(encoding="utf-8"), flags=re.S)
        for arquivo in sorted(_CONTRATOS.glob("*.sol"))
    }
    enums = {
        f"{contrato}.{nome}": tuple(m.strip() for m in corpo.split(",") if m.strip())
        for contrato, fonte in fontes.items()
        for nome, corpo in re.findall(r"\benum\s+(\w+)\s*\{([^}]*)\}", fonte)
    }
    motivos = enums.get("CompliantToken.Reason", ())
    seletores = {}

    def tipo_abi(contrato: str, tipo: str) -> _TipoABI:
        if tipo == "address":
            return _TipoABI(tipo, 2**160)
        if tipo == "bytes32":
            return _TipoABI(tipo)
        if uint := re.fullmatch(r"uint(\d*)", tipo):
            bits = int(uint[1] or "256")
            if 8 <= bits <= 256 and bits % 8 == 0:
                return _TipoABI(f"uint{bits}", 2**bits)
        if enum := enums.get(tipo if "." in tipo else f"{contrato}.{tipo}"):
            return _TipoABI("uint8", len(enum))
        raise RuntimeError(f"Tipo de erro Solidity sem suporte: {contrato}.{tipo}")

    for contrato, fonte in fontes.items():
        for nome, parametros in re.findall(r"\berror\s+(\w+)\s*\(([^)]*)\)\s*;", fonte):
            tipos = tuple(tipo_abi(contrato, p.split()[0]) for p in parametros.split(",") if p.strip())
            assinatura = f"{nome}({','.join(tipo.canonico for tipo in tipos)})"
            seletor = keccak.new(digest_bits=256, data=assinatura.encode("ascii")).digest()[:4]
            declaracao = _DeclaracaoErro(nome, assinatura, tipos)
            if seletores.setdefault(seletor, declaracao) != declaracao:
                raise RuntimeError(f"Declarações incompatíveis para o seletor de {assinatura}")
    if set(motivos) != MOTIVOS.keys() or {d.nome for d in seletores.values()} != ERROS.keys():
        raise RuntimeError("O catálogo está fora de sincronia com os contratos Solidity.")
    return motivos, seletores


_ORDEM_MOTIVOS, _SELETORES = _ler_declaracoes()
MOTIVOS = {nome: MOTIVOS[nome] for nome in _ORDEM_MOTIVOS}
MAX_RETORNO_HEX = 2 + 2 * (4 + 32 * max(len(d.tipos) for d in _SELETORES.values()))


def explicar_motivo(motivo: str | int) -> Explicacao:
    if isinstance(motivo, int) and 0 <= motivo < len(_ORDEM_MOTIVOS):
        motivo = _ORDEM_MOTIVOS[motivo]
    if motivo not in MOTIVOS:
        raise EntradaInvalida("MOTIVO_DESCONHECIDO", "O motivo informado não está no catálogo.")
    return MOTIVOS[motivo]


def explicar_erro(nome: str) -> Explicacao:
    if nome not in ERROS:
        raise EntradaInvalida("ERRO_DESCONHECIDO", "A falha informada não está no catálogo.")
    return ERROS[nome]


def decodificar_retorno(dados: str) -> ErroDecodificado:
    """Valida e lê os argumentos em ordem de declaração. Uso interno."""
    hex_dados = dados[2:] if dados.startswith(("0x", "0X")) else dados
    if (
        len(hex_dados) < 8 or len(hex_dados) % 2 or len(hex_dados) > MAX_RETORNO_HEX - 2
        or not re.fullmatch(r"[0-9a-fA-F]+", hex_dados)
    ):
        raise EntradaInvalida("DADOS_INVALIDOS", "Informe os dados completos da falha em formato hexadecimal.")
    binario = bytes.fromhex(hex_dados)
    declaracao = _SELETORES.get(binario[:4])
    if declaracao is None:
        raise EntradaInvalida("ERRO_DESCONHECIDO", "Os dados não identificam uma falha conhecida dos contratos.")
    palavras = binario[4:]
    if len(palavras) != 32 * len(declaracao.tipos):
        raise EntradaInvalida("DADOS_INVALIDOS", "O tamanho dos dados não corresponde à falha identificada.")
    argumentos = tuple(
        tipo.decodificar(palavras[inicio:inicio + 32])
        for inicio, tipo in zip(range(0, len(palavras), 32), declaracao.tipos)
    )
    return ErroDecodificado(declaracao.nome, declaracao.assinatura, argumentos)


def explicar_retorno(dados: str) -> Explicacao:
    # O pedido não prova a titularidade de uma carteira nem o papel na operação.
    return explicar_erro(decodificar_retorno(dados).nome)
