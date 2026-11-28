// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {CompliantToken} from "./CompliantToken.sol";

/// @title SecondaryMarket
/// @notice Mercado secundario P2P entre uma moeda tokenizada (USD/EUR/GBP) e
///         o BRL ficticio de pagamento. A liquidacao mora no proprio mercado
///         (SPEC 4.1) e e direta por allowance, sem escrow (SPEC 4.3): o
///         mercado nunca guarda saldo, so chama `transferFrom` nos dois
///         tokens, que revalidam todas as guardas no ponto unico de
///         movimentacao (ADR 0001).
///
/// Fluxo: vendedor publica oferta -> comprador envia proposta contra a oferta
/// (amarrada ao hash da oferta) -> vendedor aceita a proposta (amarrada ao
/// hash dos termos completos) -> tres pernas atomicas:
///   1. ativo: vendedor -> comprador (`quantity`)
///   2. pagamento: comprador -> vendedor (`gross`, em BRL)
///   3. tarifa: comprador -> destinatario da tarifa (`fee`, em BRL)
/// Qualquer perna que falhe reverte a transacao inteira.
///
/// Unidades e arredondamento (aritmetica inteira):
///   - `quantity` em unidades minimas do ativo (centavos, 2 casas).
///   - `price` = unidades minimas de BRL por 1 unidade inteira do ativo
///     (ex.: 5,85 BRL/EUR = 585).
///   - `gross` = ceil(quantity * price / 10^decimals(ativo)). Arredonda para
///     cima, a favor do vendedor: o preco efetivo nunca fica abaixo do preco
///     proposto (e portanto nunca abaixo do minimo pedido pelo vendedor).
///   - `fee` = ceil(gross * feeBps / 10_000). Arredonda para cima, a favor
///     do destinatario: dividir uma operacao em pedacos nao zera a tarifa.
///     O comprador e protegido por `maxFee`: a tarifa cobrada nunca excede o
///     teto que ele assinou na proposta.
///
/// Estado: oferta e proposta guardam Open/Cancelled/Executed. "Expired" e
/// derivado (Open com prazo vencido, `block.timestamp >= expiry`, a mesma
/// fronteira do IdentityRegistry). "Void" vale para proposta cujo oferta foi
/// executada com outra proposta, cancelada ou expirou. Sem dado pessoal: so
/// enderecos, valores e prazos.
contract SecondaryMarket is AccessControl, ReentrancyGuard {
    using SafeERC20 for IERC20;

    bytes32 public constant FEE_ADMIN_ROLE = keccak256("FEE_ADMIN_ROLE");
    bytes32 public constant MARKET_ADMIN_ROLE = keccak256("MARKET_ADMIN_ROLE");

    /// @notice Teto rigido da tarifa: 2,00%.
    uint16 public constant MAX_FEE_BPS = 200;
    uint256 public constant BPS = 10_000;
    /// @notice Prazo maximo de oferta e proposta a partir da publicacao.
    uint64 public constant MAX_TTL = 90 days;

    enum Status {
        None,
        Open,
        Cancelled,
        Expired,
        Executed,
        Void
    }

    /// @notice Perna da liquidacao que foi rejeitada pelo token.
    enum Leg {
        NONE,
        ASSET,
        PAYMENT,
        FEE
    }

    struct Offer {
        address seller;
        uint64 expiry;
        Status status; // so Open, Cancelled ou Executed em storage
        CompliantToken asset;
        uint128 quantity;
        uint128 askPrice;
    }

    struct Proposal {
        address buyer;
        uint64 expiry;
        Status status; // so Open, Cancelled ou Executed em storage
        uint256 offerId;
        uint128 price;
        uint128 maxFee;
    }

    /// @dev Valores de uma liquidacao, montados e validados antes das pernas.
    struct Settlement {
        uint256 offerId;
        address seller;
        address buyer;
        CompliantToken asset;
        uint256 quantity;
        uint256 price;
        uint256 gross;
        uint256 fee;
        address recipient;
    }

    /// @notice BRL ficticio usado como meio de pagamento.
    CompliantToken public immutable paymentToken;

    uint16 public feeBps;
    address public feeRecipient;
    bool public paused;

    uint256 public offerCount;
    uint256 public proposalCount;

    mapping(address asset => bool) public isListed;
    mapping(uint256 offerId => Offer) private _offers;
    mapping(uint256 proposalId => Proposal) private _proposals;

    event OfferPosted(
        uint256 indexed offerId,
        address indexed seller,
        address indexed asset,
        uint256 quantity,
        uint256 askPrice,
        uint64 expiry,
        bytes32 offerHash
    );
    event OfferCancelled(uint256 indexed offerId, address indexed seller);
    event ProposalSubmitted(
        uint256 indexed proposalId,
        uint256 indexed offerId,
        address indexed buyer,
        uint256 price,
        uint256 maxFee,
        uint64 expiry,
        uint256 gross,
        bytes32 termsHash
    );
    event ProposalCancelled(uint256 indexed proposalId, address indexed buyer);
    event Settled(
        uint256 indexed offerId,
        uint256 indexed proposalId,
        address indexed seller,
        address buyer,
        address asset,
        uint256 quantity,
        uint256 price,
        uint256 gross,
        uint256 fee,
        address feeRecipient
    );
    event FeeUpdated(uint16 oldBps, uint16 newBps);
    event FeeRecipientUpdated(address indexed oldRecipient, address indexed newRecipient);
    event AssetListed(address indexed asset, bool listed);
    event MarketPaused(address indexed by);
    event MarketUnpaused(address indexed by);

    error InvalidAddress();
    error InvalidAsset(address asset);
    error AssetNotListed(address asset);
    error MarketIsPaused();
    error FeeTooHigh(uint16 bps, uint16 maxBps);
    error ZeroQuantity();
    error ZeroPrice();
    error AmountTooLarge();
    error InvalidExpiry(uint64 expiry);
    error UnknownOffer(uint256 offerId);
    error UnknownProposal(uint256 proposalId);
    error OfferNotOpen(uint256 offerId, Status status);
    error ProposalNotOpen(uint256 proposalId, Status status);
    error NotSeller(uint256 offerId);
    error NotBuyer(uint256 proposalId);
    error SelfTrade();
    error PriceBelowAsk(uint256 price, uint256 askPrice);
    error OfferTermsMismatch(bytes32 expected, bytes32 provided);
    error ProposalTermsMismatch(bytes32 expected, bytes32 provided);
    error FeeAboveMax(uint256 fee, uint256 maxFee);
    /// @notice Pre-validacao de uma perna falhou. `reason` e o codigo do
    ///         proprio token, para a interface explicar em portugues.
    error SettlementBlocked(Leg leg, CompliantToken.Reason reason);

    constructor(CompliantToken paymentToken_, address admin, address feeRecipient_, uint16 feeBps_) {
        if (address(paymentToken_) == address(0) || admin == address(0) || feeRecipient_ == address(0)) {
            revert InvalidAddress();
        }
        if (feeBps_ > MAX_FEE_BPS) revert FeeTooHigh(feeBps_, MAX_FEE_BPS);
        paymentToken = paymentToken_;
        feeBps = feeBps_;
        feeRecipient = feeRecipient_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(FEE_ADMIN_ROLE, admin);
        _grantRole(MARKET_ADMIN_ROLE, admin);
        emit FeeUpdated(0, feeBps_);
        emit FeeRecipientUpdated(address(0), feeRecipient_);
    }

    // ------------------------------------------------------------ governanca

    function setFeeBps(uint16 newBps) external onlyRole(FEE_ADMIN_ROLE) {
        if (newBps > MAX_FEE_BPS) revert FeeTooHigh(newBps, MAX_FEE_BPS);
        emit FeeUpdated(feeBps, newBps);
        feeBps = newBps;
    }

    function setFeeRecipient(address newRecipient) external onlyRole(FEE_ADMIN_ROLE) {
        if (newRecipient == address(0)) revert InvalidAddress();
        emit FeeRecipientUpdated(feeRecipient, newRecipient);
        feeRecipient = newRecipient;
    }

    /// @notice Lista (ou retira) uma moeda tokenizada negociavel. So tokens
    ///         conhecidos: o mercado chama `transferFrom` neles durante a
    ///         liquidacao, entao token arbitrario nao entra.
    function setAssetListed(CompliantToken asset, bool listed) external onlyRole(MARKET_ADMIN_ROLE) {
        if (address(asset) == address(0) || address(asset) == address(paymentToken)) {
            revert InvalidAsset(address(asset));
        }
        isListed[address(asset)] = listed;
        emit AssetListed(address(asset), listed);
    }

    /// @notice Pausa publicacao, proposta e aceite. Cancelamentos continuam.
    function pause() external onlyRole(MARKET_ADMIN_ROLE) {
        paused = true;
        emit MarketPaused(msg.sender);
    }

    function unpause() external onlyRole(MARKET_ADMIN_ROLE) {
        paused = false;
        emit MarketUnpaused(msg.sender);
    }

    // --------------------------------------------------------------- oferta

    /// @notice Publica oferta de venda. Os termos ficam imutaveis.
    /// @param quantity unidades minimas do ativo (venda integral no MVP)
    /// @param askPrice preco minimo em unidades minimas de BRL por unidade inteira do ativo
    function postOffer(CompliantToken asset, uint128 quantity, uint128 askPrice, uint64 expiry)
        external
        nonReentrant
        returns (uint256 offerId)
    {
        if (paused) revert MarketIsPaused();
        if (!isListed[address(asset)]) revert AssetNotListed(address(asset));
        if (quantity == 0) revert ZeroQuantity();
        if (askPrice == 0) revert ZeroPrice();
        _checkExpiry(expiry);
        // Garante que qualquer proposta >= ask cabe nos limites de valor.
        _gross(asset, quantity, askPrice);

        offerId = ++offerCount;
        _offers[offerId] = Offer({
            seller: msg.sender,
            expiry: expiry,
            status: Status.Open,
            asset: asset,
            quantity: quantity,
            askPrice: askPrice
        });
        emit OfferPosted(offerId, msg.sender, address(asset), quantity, askPrice, expiry, offerHash(offerId));
    }

    function cancelOffer(uint256 offerId) external nonReentrant {
        Offer storage o = _offers[offerId];
        if (o.seller == address(0)) revert UnknownOffer(offerId);
        if (o.seller != msg.sender) revert NotSeller(offerId);
        Status s = offerStatus(offerId);
        if (s != Status.Open) revert OfferNotOpen(offerId, s);
        o.status = Status.Cancelled;
        emit OfferCancelled(offerId, msg.sender);
    }

    // ------------------------------------------------------------- proposta

    /// @notice Proposta de compra contra uma oferta. `expectedOfferHash`
    ///         amarra a proposta aos termos que o comprador viu (protege
    ///         contra id reatribuido em reorganizacao).
    /// @param price preco em unidades minimas de BRL por unidade inteira do ativo (>= ask)
    /// @param maxFee tarifa maxima, em unidades minimas de BRL, que o comprador aceita
    function submitProposal(uint256 offerId, bytes32 expectedOfferHash, uint128 price, uint128 maxFee, uint64 expiry)
        external
        nonReentrant
        returns (uint256 proposalId)
    {
        if (paused) revert MarketIsPaused();
        Offer storage o = _offers[offerId];
        if (o.seller == address(0)) revert UnknownOffer(offerId);
        Status s = offerStatus(offerId);
        if (s != Status.Open) revert OfferNotOpen(offerId, s);
        bytes32 h = offerHash(offerId);
        if (h != expectedOfferHash) revert OfferTermsMismatch(h, expectedOfferHash);
        if (msg.sender == o.seller) revert SelfTrade();
        if (price < o.askPrice) revert PriceBelowAsk(price, o.askPrice);
        _checkExpiry(expiry);
        uint256 gross = _gross(o.asset, o.quantity, price);

        proposalId = ++proposalCount;
        _proposals[proposalId] = Proposal({
            buyer: msg.sender,
            expiry: expiry,
            status: Status.Open,
            offerId: offerId,
            price: price,
            maxFee: maxFee
        });
        emit ProposalSubmitted(proposalId, offerId, msg.sender, price, maxFee, expiry, gross, termsHash(proposalId));
    }

    function cancelProposal(uint256 proposalId) external nonReentrant {
        Proposal storage p = _proposals[proposalId];
        if (p.buyer == address(0)) revert UnknownProposal(proposalId);
        if (p.buyer != msg.sender) revert NotBuyer(proposalId);
        Status s = proposalStatus(proposalId);
        if (s != Status.Open) revert ProposalNotOpen(proposalId, s);
        p.status = Status.Cancelled;
        emit ProposalCancelled(proposalId, msg.sender);
    }

    // ---------------------------------------------------------- liquidacao

    /// @notice O vendedor aceita uma proposta especifica e liquida as tres
    ///         pernas atomicamente. `expectedTermsHash` = `termsHash(proposalId)`
    ///         que o vendedor viu: qualquer divergencia de termos reverte.
    function acceptProposal(uint256 proposalId, bytes32 expectedTermsHash) external nonReentrant {
        Settlement memory st = _validateAccept(proposalId, expectedTermsHash);

        (Leg leg, CompliantToken.Reason reason) =
            _checkLegs(st.asset, st.seller, st.buyer, st.quantity, st.gross, st.fee, st.recipient);
        if (leg != Leg.NONE) revert SettlementBlocked(leg, reason);

        // Efeitos antes das interacoes: oferta e proposta consumidas.
        _offers[st.offerId].status = Status.Executed;
        _proposals[proposalId].status = Status.Executed;
        emit Settled(
            st.offerId,
            proposalId,
            st.seller,
            st.buyer,
            address(st.asset),
            st.quantity,
            st.price,
            st.gross,
            st.fee,
            st.recipient
        );

        // Interacoes: cada token revalida as guardas e e a autoridade final.
        IERC20(address(st.asset)).safeTransferFrom(st.seller, st.buyer, st.quantity);
        IERC20(address(paymentToken)).safeTransferFrom(st.buyer, st.seller, st.gross);
        if (st.fee != 0) IERC20(address(paymentToken)).safeTransferFrom(st.buyer, st.recipient, st.fee);
    }

    // --------------------------------------------------------------- views

    function getOffer(uint256 offerId) external view returns (Offer memory o, Status status) {
        o = _offers[offerId];
        status = offerStatus(offerId);
    }

    function getProposal(uint256 proposalId) external view returns (Proposal memory p, Status status) {
        p = _proposals[proposalId];
        status = proposalStatus(proposalId);
    }

    function offerStatus(uint256 offerId) public view returns (Status) {
        Offer storage o = _offers[offerId];
        Status s = o.status;
        if (s == Status.Open && block.timestamp >= o.expiry) return Status.Expired;
        return s;
    }

    function proposalStatus(uint256 proposalId) public view returns (Status) {
        Proposal storage p = _proposals[proposalId];
        Status s = p.status;
        if (s != Status.Open) return s;
        if (block.timestamp >= p.expiry) return Status.Expired;
        if (offerStatus(p.offerId) != Status.Open) return Status.Void;
        return Status.Open;
    }

    /// @notice Hash dos termos imutaveis de uma oferta.
    function offerHash(uint256 offerId) public view returns (bytes32) {
        Offer storage o = _offers[offerId];
        return keccak256(
            abi.encode(block.chainid, address(this), offerId, o.seller, address(o.asset), o.quantity, o.askPrice, o.expiry)
        );
    }

    /// @notice Hash dos termos completos (oferta + proposta) que o vendedor aceita.
    function termsHash(uint256 proposalId) public view returns (bytes32) {
        Proposal storage p = _proposals[proposalId];
        return keccak256(abi.encode(offerHash(p.offerId), proposalId, p.buyer, p.price, p.maxFee, p.expiry));
    }

    /// @notice Valores que a liquidacao cobraria agora (tarifa vigente).
    function quote(uint256 proposalId) public view returns (uint256 gross, uint256 fee) {
        Proposal storage p = _proposals[proposalId];
        if (p.buyer == address(0)) revert UnknownProposal(proposalId);
        Offer storage o = _offers[p.offerId];
        gross = _gross(o.asset, o.quantity, p.price);
        fee = _fee(gross);
    }

    /// @notice Pre-validacao das tres pernas com a mesma funcao usada no
    ///         aceite. Nao cobre estado da ordem (ver `offerStatus` e
    ///         `proposalStatus`) nem tarifa acima de `maxFee`.
    function previewSettlement(uint256 proposalId)
        external
        view
        returns (bool ok, Leg leg, CompliantToken.Reason reason, uint256 gross, uint256 fee)
    {
        (gross, fee) = quote(proposalId);
        Proposal storage p = _proposals[proposalId];
        Offer storage o = _offers[p.offerId];
        (leg, reason) = _checkLegs(o.asset, o.seller, p.buyer, o.quantity, gross, fee, feeRecipient);
        ok = leg == Leg.NONE;
    }

    // ------------------------------------------------------------ internos

    /// @dev Checagens de estado do aceite (pausa, autoria, status, prazo,
    ///      termos, listagem e tarifa maxima).
    function _validateAccept(uint256 proposalId, bytes32 expectedTermsHash)
        internal
        view
        returns (Settlement memory st)
    {
        if (paused) revert MarketIsPaused();
        Proposal storage p = _proposals[proposalId];
        if (p.buyer == address(0)) revert UnknownProposal(proposalId);
        st.offerId = p.offerId;
        Offer storage o = _offers[st.offerId];
        if (o.seller != msg.sender) revert NotSeller(st.offerId);

        Status s = offerStatus(st.offerId);
        if (s != Status.Open) revert OfferNotOpen(st.offerId, s);
        s = proposalStatus(proposalId);
        if (s != Status.Open) revert ProposalNotOpen(proposalId, s);
        bytes32 h = termsHash(proposalId);
        if (h != expectedTermsHash) revert ProposalTermsMismatch(h, expectedTermsHash);

        st.asset = o.asset;
        if (!isListed[address(st.asset)]) revert AssetNotListed(address(st.asset));
        st.seller = o.seller;
        st.buyer = p.buyer;
        st.quantity = o.quantity;
        st.price = p.price;
        st.gross = _gross(st.asset, st.quantity, st.price);
        st.fee = _fee(st.gross);
        if (st.fee > p.maxFee) revert FeeAboveMax(st.fee, p.maxFee);
        st.recipient = feeRecipient;
    }

    function _checkExpiry(uint64 expiry) internal view {
        if (expiry <= block.timestamp || expiry > block.timestamp + MAX_TTL) revert InvalidExpiry(expiry);
    }

    /// @dev ceil(quantity * price / 10^decimals). Limitado a uint128 para que
    ///      gross + fee nunca estoure.
    function _gross(CompliantToken asset, uint256 quantity, uint256 price) internal view returns (uint256 g) {
        g = Math.mulDiv(quantity, price, 10 ** uint256(asset.decimals()), Math.Rounding.Ceil);
        if (g > type(uint128).max) revert AmountTooLarge();
    }

    /// @dev ceil(gross * feeBps / 10_000).
    function _fee(uint256 gross) internal view returns (uint256) {
        return Math.mulDiv(gross, feeBps, BPS, Math.Rounding.Ceil);
    }

    /// @dev Pergunta a cada token se a perna passaria agora, com o mercado
    ///      como operador. A cobranca total em BRL (gross + fee) e checada em
    ///      conjunto: saldo, carencia e allowance do comprador.
    function _checkLegs(
        CompliantToken asset,
        address seller,
        address buyer,
        uint256 quantity,
        uint256 gross,
        uint256 fee,
        address recipient
    ) internal view returns (Leg, CompliantToken.Reason) {
        bool ok;
        CompliantToken.Reason r;
        (ok, r) = asset.canTransferFrom(address(this), seller, buyer, quantity);
        if (!ok) return (Leg.ASSET, r);
        (ok, r) = paymentToken.canTransferFrom(address(this), buyer, seller, gross);
        if (!ok) return (Leg.PAYMENT, r);
        if (fee != 0) {
            (ok, r) = paymentToken.canTransferFrom(address(this), buyer, recipient, fee);
            if (!ok) return (Leg.FEE, r);
            uint256 total = gross + fee;
            if (paymentToken.balanceOf(buyer) < total) return (Leg.FEE, CompliantToken.Reason.INSUFFICIENT_BALANCE);
            if (paymentToken.unlockedBalanceOf(buyer) < total) return (Leg.FEE, CompliantToken.Reason.LOCKUP_ACTIVE);
            if (paymentToken.allowance(buyer, address(this)) < total) {
                return (Leg.FEE, CompliantToken.Reason.INSUFFICIENT_ALLOWANCE);
            }
        }
        return (Leg.NONE, CompliantToken.Reason.OK);
    }
}
