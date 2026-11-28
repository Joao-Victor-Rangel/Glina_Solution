// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import {Math} from "@openzeppelin/contracts/utils/math/Math.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {CompliantToken} from "../../../../contracts/src/CompliantToken.sol";
import {TokenizedCurrency} from "../../../../contracts/src/TokenizedCurrency.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";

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
/// Qualquer perna que falhe reverte a transacao inteira. Cada perna confere o
/// delta real de saldo de quem envia e de quem recebe (`LegNotDelivered`).
///
/// A proposta exige a tesouraria e os compromissos de politica (versao e
/// hash) vistos pelo comprador. Todos entram no `termsHash`. O aceite
/// revalida as politicas e usa a tesouraria congelada.
///
/// Unidades e arredondamento (aritmetica inteira):
///   - `quantity` em unidades minimas do ativo (centavos, 2 casas).
///   - `price` = unidades minimas de BRL por 1 unidade inteira do ativo
///     (ex.: 5,85 BRL/EUR = 585).
///   - `gross` = ceil(quantity * price / 10^decimals(ativo)). Arredonda para
///     cima, a favor do vendedor: o preco efetivo nunca fica abaixo do preco
///     proposto (e portanto nunca abaixo do minimo pedido pelo vendedor).
///   - `fee` = ceil(gross * feeBps / 10_000), com a taxa vigente no aceite.
///     Arredonda para cima, a favor do destinatario: dividir uma operacao em
///     pedacos nao zera a tarifa. O comprador e protegido por `maxFee`: a
///     tarifa cobrada nunca excede o teto que ele fixou na proposta. A
///     proposta e o aceite tambem respeitam o teto efetivo de 2% do bruto.
///
/// Estado: oferta e proposta guardam Open/Cancelled/Executed. "Expired" e
/// derivado (Open com prazo vencido, `block.timestamp >= expiry`, a mesma
/// fronteira do IdentityRegistry). "Void" vale para proposta aberta cuja
/// oferta foi executada com outra proposta, cancelada ou expirou. Sem dado
/// pessoal: so enderecos, valores e prazos.
contract SecondaryMarket is AccessControl, ReentrancyGuard {
    using SafeERC20 for IERC20;

    bytes32 public constant FEE_ADMIN_ROLE = keccak256("FEE_ADMIN_ROLE");
    bytes32 public constant MARKET_ADMIN_ROLE = keccak256("MARKET_ADMIN_ROLE");

    /// @notice Teto rigido nominal e efetivo: 2,00%.
    uint16 public constant MAX_FEE_BPS = 200;
    uint256 public constant BPS = 10_000;
    /// @notice Prazo maximo de oferta e proposta a partir da publicacao.
    uint64 public constant MAX_TTL = 90 days;
    bytes3 public constant PAYMENT_CODE = "BRL";

    enum Status {
        None,
        Open,
        Cancelled,
        Expired,
        Executed,
        Void
    }

    /// @notice Perna da liquidacao.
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
        address feeRecipient; // congelado no envio
        uint32 assetPolicyVersion; // congelada no envio
        uint32 paymentPolicyVersion; // congelada no envio
        bytes32 assetPolicyHash;
        bytes32 paymentPolicyHash;
    }

    struct ProposalCommitments {
        address feeRecipient;
        uint32 assetPolicyVersion;
        uint32 paymentPolicyVersion;
        bytes32 assetPolicyHash;
        bytes32 paymentPolicyHash;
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
    TokenizedCurrency public immutable paymentToken;
    bytes32 public immutable currencyCodeHash;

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
        address feeRecipient,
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
    error InvalidPaymentToken(address token);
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
    error FeeRecipientIsParty();
    error PriceBelowAsk(uint256 price, uint256 askPrice);
    error OfferTermsMismatch(bytes32 expected, bytes32 provided);
    error ProposalTermsMismatch(bytes32 expected, bytes32 provided);
    error FeeAboveMax(uint256 fee, uint256 maxFee);
    error EffectiveFeeTooHigh(uint256 fee, uint256 gross);
    error FeeRecipientChanged(address committed, address current);
    error PolicyVersionChanged(address token, uint32 committed, uint32 current);
    error PolicyHashChanged(address token, bytes32 committed, bytes32 current);
    error MarketCredentialNotExcluded();
    error NonzeroMarketBalance(address token);
    /// @notice Pre-validacao de uma perna falhou. `reason` e o codigo do
    ///         proprio token, para a interface explicar em portugues.
    error SettlementBlocked(Leg leg, CompliantToken.Reason reason);
    /// @notice O token reportou sucesso sem mover exatamente o valor.
    error LegNotDelivered(Leg leg);

    constructor(TokenizedCurrency paymentToken_, address admin, address feeRecipient_, uint16 feeBps_) {
        if (address(paymentToken_) == address(0) || admin == address(0)) revert InvalidAddress();
        currencyCodeHash = keccak256(type(TokenizedCurrency).runtimeCode);
        if (address(paymentToken_).codehash != currencyCodeHash || paymentToken_.currencyCode() != PAYMENT_CODE
            || paymentToken_.decimals() != 2) {
            revert InvalidPaymentToken(address(paymentToken_));
        }
        if (address(paymentToken_.identity()).codehash != keccak256(type(IdentityRegistry).runtimeCode)) {
            revert InvalidPaymentToken(address(paymentToken_));
        }
        if (feeBps_ > MAX_FEE_BPS) revert FeeTooHigh(feeBps_, MAX_FEE_BPS);
        paymentToken = paymentToken_;
        _checkZeroBalance(paymentToken_);
        feeBps = feeBps_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(FEE_ADMIN_ROLE, admin);
        _grantRole(MARKET_ADMIN_ROLE, admin);
        emit FeeUpdated(0, feeBps_);
        _setFeeRecipient(feeRecipient_);
    }

    // ------------------------------------------------------------ governanca

    function setFeeBps(uint16 newBps) external onlyRole(FEE_ADMIN_ROLE) {
        if (newBps > MAX_FEE_BPS) revert FeeTooHigh(newBps, MAX_FEE_BPS);
        emit FeeUpdated(feeBps, newBps);
        feeBps = newBps;
    }

    /// @notice Vale para propostas enviadas daqui em diante; as pendentes
    ///         mantem o destinatario congelado.
    function setFeeRecipient(address newRecipient) external onlyRole(FEE_ADMIN_ROLE) {
        _setFeeRecipient(newRecipient);
    }

    /// @notice Lista (ou retira) uma moeda tokenizada negociavel. So entra
    ///         `TokenizedCurrency` do projeto: com codigo, mesmo registro de
    ///         identidade do BRL, codigo de moeda nao vazio e diferente de BRL.
    ///         A admissao autentica o bytecode antes de chamar o token. A
    ///         liquidacao ainda confere os deltas de saldo de cada perna.
    function setAssetListed(CompliantToken asset, bool listed) external onlyRole(MARKET_ADMIN_ROLE) {
        if (listed) _checkListable(asset);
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
        // Garante que a oferta pelo preco pedido cabe nos limites de valor.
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

    /// @notice Cancela a oferta. `expectedOfferHash` impede cancelar outra
    ///         oferta do mesmo vendedor que herdou o id numa reorganizacao.
    function cancelOffer(uint256 offerId, bytes32 expectedOfferHash) external nonReentrant {
        Offer storage o = _offers[offerId];
        if (o.seller == address(0)) revert UnknownOffer(offerId);
        if (o.seller != msg.sender) revert NotSeller(offerId);
        Status s = offerStatus(offerId);
        if (s != Status.Open) revert OfferNotOpen(offerId, s);
        bytes32 h = offerHash(offerId);
        if (h != expectedOfferHash) revert OfferTermsMismatch(h, expectedOfferHash);
        o.status = Status.Cancelled;
        emit OfferCancelled(offerId, msg.sender);
    }

    // ------------------------------------------------------------- proposta

    /// @notice Proposta de compra contra uma oferta. `expectedOfferHash`
    ///         amarra a proposta aos termos que o comprador viu (protege
    ///         contra id reatribuido em reorganizacao).
    /// @param price preco em unidades minimas de BRL por unidade inteira do ativo (>= ask)
    /// @param maxFee tarifa maxima, em unidades minimas de BRL, que o comprador aceita
    function submitProposal(
        uint256 offerId,
        bytes32 expectedOfferHash,
        uint128 price,
        uint128 maxFee,
        uint64 expiry,
        ProposalCommitments calldata expected
    ) external nonReentrant returns (uint256 proposalId) {
        if (paused) revert MarketIsPaused();
        Offer storage o = _offers[offerId];
        if (o.seller == address(0)) revert UnknownOffer(offerId);
        Status s = offerStatus(offerId);
        if (s != Status.Open) revert OfferNotOpen(offerId, s);
        bytes32 h = offerHash(offerId);
        if (h != expectedOfferHash) revert OfferTermsMismatch(h, expectedOfferHash);
        if (msg.sender == o.seller) revert SelfTrade();
        address recipient = feeRecipient;
        if (recipient != expected.feeRecipient) revert FeeRecipientChanged(expected.feeRecipient, recipient);
        // Partes distintas: as tres pernas creditam carteiras diferentes, entao
        // a pre-validacao perna a perna coincide com a execucao.
        if (recipient == msg.sender || recipient == o.seller) revert FeeRecipientIsParty();
        if (price < o.askPrice) revert PriceBelowAsk(price, o.askPrice);
        _checkExpiry(expiry);
        uint256 gross = _gross(o.asset, o.quantity, price);
        _checkEffectiveFee(gross, _fee(gross));
        _checkPolicy(o.asset, expected.assetPolicyVersion, expected.assetPolicyHash);
        _checkPolicy(paymentToken, expected.paymentPolicyVersion, expected.paymentPolicyHash);

        proposalId = ++proposalCount;
        _proposals[proposalId] = Proposal({
            buyer: msg.sender,
            expiry: expiry,
            status: Status.Open,
            offerId: offerId,
            price: price,
            maxFee: maxFee,
            feeRecipient: recipient,
            assetPolicyVersion: expected.assetPolicyVersion,
            paymentPolicyVersion: expected.paymentPolicyVersion,
            assetPolicyHash: expected.assetPolicyHash,
            paymentPolicyHash: expected.paymentPolicyHash
        });
        emit ProposalSubmitted(
            proposalId, offerId, msg.sender, price, maxFee, expiry, gross, recipient, termsHash(proposalId)
        );
    }

    /// @notice Cancela a proposta. `expectedTermsHash` impede cancelar outra
    ///         proposta do mesmo comprador que herdou o id numa reorganizacao.
    function cancelProposal(uint256 proposalId, bytes32 expectedTermsHash) external nonReentrant {
        Proposal storage p = _proposals[proposalId];
        if (p.buyer == address(0)) revert UnknownProposal(proposalId);
        if (p.buyer != msg.sender) revert NotBuyer(proposalId);
        Status s = proposalStatus(proposalId);
        if (s != Status.Open) revert ProposalNotOpen(proposalId, s);
        bytes32 h = termsHash(proposalId);
        if (h != expectedTermsHash) revert ProposalTermsMismatch(h, expectedTermsHash);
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
        _move(IERC20(address(st.asset)), st.seller, st.buyer, st.quantity, Leg.ASSET);
        _move(IERC20(address(paymentToken)), st.buyer, st.seller, st.gross, Leg.PAYMENT);
        // Mutante: omite a transferencia da tarifa ao destinatario.
    }

    // --------------------------------------------------------------- views

    function proposalCommitments(CompliantToken asset) external view returns (ProposalCommitments memory) {
        if (!isListed[address(asset)]) revert AssetNotListed(address(asset));
        return ProposalCommitments(
            feeRecipient, asset.policyVersion(), paymentToken.policyVersion(), asset.policyHash(), paymentToken.policyHash()
        );
    }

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

    /// @dev Prazo proprio tem precedencia sobre Void: uma proposta pode
    ///      aparecer Void e, depois do proprio prazo, Expired.
    function proposalStatus(uint256 proposalId) public view returns (Status) {
        Proposal storage p = _proposals[proposalId];
        Status s = p.status;
        if (s != Status.Open) return s;
        if (block.timestamp >= p.expiry) return Status.Expired;
        if (offerStatus(p.offerId) != Status.Open) return Status.Void;
        return Status.Open;
    }

    /// @notice Hash dos termos imutaveis de uma oferta (dominio: chainId e mercado).
    function offerHash(uint256 offerId) public view returns (bytes32) {
        Offer storage o = _offers[offerId];
        return keccak256(
            abi.encode(block.chainid, address(this), offerId, o.seller, address(o.asset), o.quantity, o.askPrice, o.expiry)
        );
    }

    /// @notice Hash dos termos completos (oferta + proposta) que o vendedor aceita.
    function termsHash(uint256 proposalId) public view returns (bytes32) {
        Proposal storage p = _proposals[proposalId];
        return keccak256(
            abi.encode(
                offerHash(p.offerId),
                proposalId,
                p.buyer,
                p.price,
                p.maxFee,
                p.expiry,
                p.feeRecipient,
                p.assetPolicyVersion,
                p.paymentPolicyVersion,
                p.assetPolicyHash,
                p.paymentPolicyHash
            )
        );
    }

    /// @notice Valores que a liquidacao cobraria agora (taxa vigente).
    function quote(uint256 proposalId) public view returns (uint256 gross, uint256 fee) {
        Proposal storage p = _proposals[proposalId];
        if (p.buyer == address(0)) revert UnknownProposal(proposalId);
        Offer storage o = _offers[p.offerId];
        gross = _gross(o.asset, o.quantity, p.price);
        fee = _fee(gross);
    }

    /// @notice Pre-validacao das tres pernas com a mesma funcao usada no
    ///         aceite. Nao cobre estado da ordem (ver `offerStatus` e
    ///         `proposalStatus`), pausa, listagem, versao de politica nem
    ///         limites de tarifa; para isso, simular `acceptProposal`.
    function previewSettlement(uint256 proposalId)
        external
        view
        returns (bool ok, Leg leg, CompliantToken.Reason reason, uint256 gross, uint256 fee)
    {
        (gross, fee) = quote(proposalId);
        Proposal storage p = _proposals[proposalId];
        Offer storage o = _offers[p.offerId];
        (leg, reason) = _checkLegs(o.asset, o.seller, p.buyer, o.quantity, gross, fee, p.feeRecipient);
        ok = leg == Leg.NONE;
    }

    // ------------------------------------------------------------ internos

    function _setFeeRecipient(address newRecipient) internal {
        if (newRecipient == address(0) || newRecipient == address(this)) revert InvalidAddress();
        emit FeeRecipientUpdated(feeRecipient, newRecipient);
        feeRecipient = newRecipient;
    }

    function _checkListable(CompliantToken asset) internal view {
        address a = address(asset);
        if (a.codehash != currencyCodeHash) revert InvalidAsset(a);
        bytes3 code = TokenizedCurrency(a).currencyCode();
        IdentityRegistry registry = paymentToken.identity();
        if (code == bytes3(0) || code == PAYMENT_CODE || asset.identity() != registry || asset.decimals() != 2) {
            revert InvalidAsset(a);
        }
        if (!registry.permanentlyExcluded(address(this))) revert MarketCredentialNotExcluded();
        _checkZeroBalance(paymentToken);
        _checkZeroBalance(asset);
    }

    function _checkZeroBalance(CompliantToken token) private view {
        if (token.balanceOf(address(this)) != 0) revert NonzeroMarketBalance(address(token));
    }

    /// @dev Checagens de estado do aceite (pausa, autoria, status, prazo,
    ///      termos, listagem, versao de politica e tarifa maxima).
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
        _checkPolicy(st.asset, p.assetPolicyVersion, p.assetPolicyHash);
        _checkPolicy(paymentToken, p.paymentPolicyVersion, p.paymentPolicyHash);

        st.seller = o.seller;
        st.buyer = p.buyer;
        st.quantity = o.quantity;
        st.price = p.price;
        st.gross = _gross(st.asset, st.quantity, st.price);
        st.fee = _fee(st.gross);
        _checkEffectiveFee(st.gross, st.fee);
        if (st.fee > p.maxFee) revert FeeAboveMax(st.fee, p.maxFee);
        st.recipient = p.feeRecipient;
    }

    function _checkPolicy(CompliantToken token, uint32 version, bytes32 hash) internal view {
        uint32 current = token.policyVersion();
        if (current != version) revert PolicyVersionChanged(address(token), version, current);
        bytes32 currentHash = token.policyHash();
        if (currentHash != hash) revert PolicyHashChanged(address(token), hash, currentHash);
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

    function _checkEffectiveFee(uint256 gross, uint256 fee) private pure {
        // Ambos cabem em uint128. Comparacao exata em centavos, sem arredondar o teto.
        if (fee * BPS > gross * MAX_FEE_BPS) revert EffectiveFeeTooHigh(fee, gross);
    }

    /// @dev Uma perna: `transferFrom` e conferencia do delta real nas duas
    ///      pontas (`from != to` e garantido pelas regras de proposta).
    function _move(IERC20 token, address from, address to, uint256 amount, Leg leg) internal {
        uint256 fromBefore = token.balanceOf(from);
        uint256 toBefore = token.balanceOf(to);
        token.safeTransferFrom(from, to, amount);
        if (token.balanceOf(to) != toBefore + amount || fromBefore - token.balanceOf(from) != amount) {
            revert LegNotDelivered(leg);
        }
    }

    /// @dev Pergunta a cada token se a perna passaria agora, com o mercado
    ///      como operador. A cobranca total em BRL (gross + fee) e checada em
    ///      conjunto: saldo, carencia e allowance do comprador. Como vendedor,
    ///      comprador e destinatario sao distintos, nenhuma perna credita a
    ///      mesma carteira que outra, e a checagem isolada do teto e exata.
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
