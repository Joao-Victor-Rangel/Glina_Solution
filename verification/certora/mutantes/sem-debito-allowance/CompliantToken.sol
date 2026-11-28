// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {AccessControl} from "@openzeppelin/contracts/access/AccessControl.sol";
import {IdentityRegistry} from "../../../../contracts/src/IdentityRegistry.sol";

/// @title CompliantToken
/// @notice Base comum de cotas e moedas tokenizadas. Todas as movimentacoes
///         (transfer, transferFrom, emissao e resgate) passam por `_update`,
///         o unico ponto onde as guardas sao aplicadas. `canTransfer` usa a
///         mesma funcao `_check`, entao a pre-validacao da tela e a regra
///         executada no contrato nao podem divergir.
/// @dev Quatro politicas: carteira aprovada, jurisdicao (grupo de
///      elegibilidade), carencia (lockup na emissao) e concentracao (teto
///      absoluto por carteira).
abstract contract CompliantToken is ERC20, AccessControl {
    bytes32 public constant POLICY_ADMIN_ROLE = keccak256("POLICY_ADMIN_ROLE");
    bytes32 public constant ISSUER_ROLE = keccak256("ISSUER_ROLE");
    bytes32 public constant REDEEMER_ROLE = keccak256("REDEEMER_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    /// @notice Carencia maxima que a governanca pode configurar.
    uint64 public constant MAX_LOCKUP = 730 days;

    /// @notice Motivo estruturado de rejeicao (mapeado para portugues na interface).
    enum Reason {
        OK,
        PAUSED,
        SENDER_NOT_APPROVED,
        RECIPIENT_NOT_APPROVED,
        SENDER_JURISDICTION,
        RECIPIENT_JURISDICTION,
        LOCKUP_ACTIVE,
        CONCENTRATION_EXCEEDED,
        INSUFFICIENT_BALANCE,
        INVALID_ADDRESS,
        ZERO_ISSUE,
        SUPPLY_LIMIT,
        INSUFFICIENT_ALLOWANCE,
        // R10 (lastro, so em TokenizedCurrency). Acrescentados no fim: os
        // codigos anteriores nao mudam.
        RESERVE_NOT_CONFIGURED,
        RESERVE_STALE,
        INSUFFICIENT_COVERAGE
    }

    struct Policy {
        /// @dev Teto absoluto de saldo por carteira. 0 = sem teto.
        uint256 maxBalance;
        /// @dev Bit i ligado = grupo de elegibilidade i aceito. Nunca 0.
        uint256 allowedGroups;
        /// @dev Carencia aplicada a cada emissao. 0 = sem carencia.
        uint64 lockupSeconds;
    }

    struct Lock {
        uint256 amount;
        uint64 until;
    }

    // Somente o construtor escreve nestes campos. O bytecode de execucao
    // permanece identico entre instancias, para autenticacao no mercado.
    IdentityRegistry public identity;
    uint8 private _decimals;

    Policy private _policy;
    uint32 public policyVersion;
    bool public paused;
    mapping(address holder => Lock) private _locks;
    mapping(address owner => mapping(address spender => uint256)) private _allowanceGenerations;

    event PolicyUpdated(uint32 indexed version, uint256 maxBalance, uint256 allowedGroups, uint64 lockupSeconds);
    event Paused(address indexed by);
    event Unpaused(address indexed by);
    event Issued(address indexed to, uint256 amount, uint64 lockedUntil);
    event Redeemed(address indexed from, uint256 amount, address indexed operator);

    error TokenPaused();
    error WalletNotApproved(address wallet);
    error JurisdictionDenied(address wallet);
    error LockupActive(uint256 unlocked, uint256 requested);
    error ConcentrationExceeded(uint256 balanceAfter, uint256 cap);
    error InsufficientBalance(uint256 balance, uint256 requested);
    error InvalidPolicy();
    error InvalidAddress();
    error ZeroIssue();
    error SupplyLimit();

    constructor(
        string memory name_,
        string memory symbol_,
        uint8 decimals_,
        IdentityRegistry identity_,
        address admin,
        Policy memory initialPolicy
    ) ERC20(name_, symbol_) {
        if (address(identity_) == address(0) || admin == address(0)) revert InvalidAddress();
        identity = identity_;
        _decimals = decimals_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(POLICY_ADMIN_ROLE, admin);
        _grantRole(ISSUER_ROLE, admin);
        _grantRole(REDEEMER_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
        _setPolicy(initialPolicy);
    }

    // ---------------------------------------------------------------- views

    function decimals() public view override returns (uint8) {
        return _decimals;
    }

    function policy() external view returns (Policy memory) {
        return _policy;
    }

    function policyHash() external view returns (bytes32) {
        return keccak256(abi.encode(_policy));
    }

    function allowance(address owner, address spender) public view override returns (uint256) {
        uint256 value = super.allowance(owner, spender);
        if (value == 0 || _allowanceGenerations[owner][spender] != _generations(owner, spender)) return 0;
        return value;
    }

    function _approve(address owner, address spender, uint256 value, bool emitEvent) internal override {
        super._approve(owner, spender, value, emitEvent);
        if (emitEvent && value != 0) _allowanceGenerations[owner][spender] = _generations(owner, spender);
    }

    function _generations(address owner, address spender) private view returns (uint256) {
        return (uint256(identity.credentialGeneration(owner)) << 128) | identity.credentialGeneration(spender);
    }

    /// @notice Saldo ainda em carencia.
    function lockedBalanceOf(address holder) public view returns (uint256) {
        Lock memory l = _locks[holder];
        if (l.until <= block.timestamp) return 0;
        uint256 bal = balanceOf(holder);
        return l.amount < bal ? l.amount : bal;
    }

    function unlockedBalanceOf(address holder) public view returns (uint256) {
        return balanceOf(holder) - lockedBalanceOf(holder);
    }

    function lockOf(address holder) external view returns (uint256 amount, uint64 until) {
        Lock memory l = _locks[holder];
        return (l.amount, l.until);
    }

    /// @notice Pre-validacao de `transfer` chamado por `from`. Mesma regra de `_update`.
    function canTransfer(address from, address to, uint256 amount) public view returns (bool ok, Reason reason) {
        if (from == address(0) || to == address(0)) return (false, Reason.INVALID_ADDRESS);
        reason = _check(from, to, amount);
        ok = reason == Reason.OK;
    }

    /// @notice Pre-validacao de `transferFrom` chamado por `spender`: guardas + allowance.
    function canTransferFrom(address spender, address from, address to, uint256 amount)
        external
        view
        returns (bool ok, Reason reason)
    {
        (ok, reason) = canTransfer(from, to, amount);
        if (ok && allowance(from, spender) < amount) return (false, Reason.INSUFFICIENT_ALLOWANCE);
    }

    /// @notice Pre-validacao de emissao: guardas comuns e, depois, as da
    ///         extensao (`_issueCheck`, ex.: lastro), na mesma ordem da execucao.
    function canIssue(address to, uint256 amount) external view returns (bool ok, Reason reason) {
        if (to == address(0)) return (false, Reason.INVALID_ADDRESS);
        reason = _check(address(0), to, amount);
        if (reason == Reason.OK) reason = _issueCheck(to, amount);
        ok = reason == Reason.OK;
    }

    // ------------------------------------------------------------ operacoes

    function issue(address to, uint256 amount) external onlyRole(ISSUER_ROLE) {
        _mint(to, amount);
    }

    /// @notice Resgate pela instituicao. Funciona mesmo para carteira revogada
    ///         (revogacao nao confisca; o resgate e a saida controlada).
    function redeem(address from, uint256 amount) external onlyRole(REDEEMER_ROLE) {
        _burn(from, amount);
    }

    // ----------------------------------------------------------- governanca

    function setPolicy(Policy calldata newPolicy) external onlyRole(POLICY_ADMIN_ROLE) {
        _setPolicy(newPolicy);
    }

    function pause() external onlyRole(PAUSER_ROLE) {
        paused = true;
        emit Paused(msg.sender);
    }

    function unpause() external onlyRole(PAUSER_ROLE) {
        paused = false;
        emit Unpaused(msg.sender);
    }

    // ------------------------------------------------------------- internos

    function _spendAllowance(address owner, address spender, uint256 value) internal view override {
        uint256 approved = allowance(owner, spender);
        if (approved < value) revert ERC20InsufficientAllowance(spender, approved, value);
    }

    function _setPolicy(Policy memory p) internal {
        if (p.allowedGroups == 0 || p.lockupSeconds > MAX_LOCKUP) revert InvalidPolicy();
        _policy = p;
        unchecked {
            ++policyVersion;
        }
        emit PolicyUpdated(policyVersion, p.maxBalance, p.allowedGroups, p.lockupSeconds);
    }

    function _groupAllowed(address wallet) internal view returns (bool) {
        uint8 group = identity.eligibilityGroupOf(wallet);
        return (_policy.allowedGroups >> group) & 1 == 1;
    }

    /// @dev Guardas. `from == 0` = emissao. Resgate (`to == 0`) nao passa
    ///      por aqui: e uma operacao administrativa com papel proprio.
    function _check(address from, address to, uint256 amount) internal view returns (Reason) {
        if (paused) return Reason.PAUSED;

        if (from != address(0)) {
            if (!identity.isVerified(from)) return Reason.SENDER_NOT_APPROVED;
            if (!_groupAllowed(from)) return Reason.SENDER_JURISDICTION;
        }
        if (!identity.isVerified(to)) return Reason.RECIPIENT_NOT_APPROVED;
        if (!_groupAllowed(to)) return Reason.RECIPIENT_JURISDICTION;

        if (from != address(0)) {
            uint256 bal = balanceOf(from);
            if (amount > bal) return Reason.INSUFFICIENT_BALANCE;
            if (amount > bal - lockedBalanceOf(from)) return Reason.LOCKUP_ACTIVE;
        } else {
            // Emissao zero nao altera saldo e nao pode mexer na carencia.
            if (amount == 0) return Reason.ZERO_ISSUE;
            if (amount > type(uint256).max - totalSupply()) return Reason.SUPPLY_LIMIT;
        }

        // Teto: so quando algo entra de fato na carteira. Comparacao sem soma
        // para nao estourar.
        uint256 cap = _policy.maxBalance;
        if (cap != 0 && from != to && amount != 0) {
            if (amount > cap || balanceOf(to) > cap - amount) return Reason.CONCENTRATION_EXCEEDED;
        }
        return Reason.OK;
    }

    function _revertFor(Reason reason, address from, address to, uint256 amount) internal view {
        if (reason == Reason.PAUSED) revert TokenPaused();
        if (reason == Reason.SENDER_NOT_APPROVED) revert WalletNotApproved(from);
        if (reason == Reason.RECIPIENT_NOT_APPROVED) revert WalletNotApproved(to);
        if (reason == Reason.SENDER_JURISDICTION) revert JurisdictionDenied(from);
        if (reason == Reason.RECIPIENT_JURISDICTION) revert JurisdictionDenied(to);
        if (reason == Reason.INSUFFICIENT_BALANCE) revert InsufficientBalance(balanceOf(from), amount);
        if (reason == Reason.LOCKUP_ACTIVE) revert LockupActive(unlockedBalanceOf(from), amount);
        if (reason == Reason.ZERO_ISSUE) revert ZeroIssue();
        if (reason == Reason.SUPPLY_LIMIT) revert SupplyLimit();
        if (reason == Reason.CONCENTRATION_EXCEEDED) {
            // Sem overflow: supply ja validado (emissao) ou amount <= saldo do remetente.
            revert ConcentrationExceeded(balanceOf(to) + amount, _policy.maxBalance);
        }
    }

    /// @dev Motivo estruturado das guardas da extensao para emissao. Chamado
    ///      so depois de `_check` dar OK (supply + amount nao estoura).
    function _issueCheck(address, uint256) internal view virtual returns (Reason) {
        return Reason.OK;
    }

    /// @dev Hook para extensoes (ex.: lastro em TokenizedCurrency). Executado
    ///      antes de alterar o supply: `totalSupply()` ainda e o passivo L.
    function _beforeIssue(address to, uint256 amount) internal view virtual {}

    /// @dev Hook apos resgate (ex.: contador de resgates para o lastro).
    function _afterRedeem(address from, uint256 amount) internal virtual {}

    /// @dev Ponto unico de movimentacao: transfer, transferFrom, _mint e _burn.
    function _update(address from, address to, uint256 amount) internal override {
        if (to == address(0)) {
            // Resgate: so via `redeem` (papel REDEEMER). Ajusta a trava ao novo saldo.
            super._update(from, to, amount);
            Lock storage lk = _locks[from];
            uint256 bal = balanceOf(from);
            if (lk.amount > bal) lk.amount = bal;
            _afterRedeem(from, amount);
            emit Redeemed(from, amount, msg.sender);
            return;
        }

        Reason reason = _check(from, to, amount);
        if (reason != Reason.OK) _revertFor(reason, from, to, amount);

        if (from == address(0)) {
            _beforeIssue(to, amount);
            super._update(from, to, amount);
            uint64 lockedUntil = _applyLock(to, amount);
            emit Issued(to, amount, lockedUntil);
        } else {
            super._update(from, to, amount);
        }
    }

    /// @dev Trava conservadora: soma a nova quantidade a trava vigente e
    ///      estende o prazo ao maior. Nunca libera antes do previsto.
    function _applyLock(address to, uint256 amount) private returns (uint64) {
        uint64 lockup = _policy.lockupSeconds;
        if (lockup == 0) return 0;
        Lock storage lk = _locks[to];
        uint64 until = uint64(block.timestamp) + lockup;
        if (lk.until <= block.timestamp) {
            lk.amount = amount;
        } else {
            lk.amount += amount;
        }
        if (until > lk.until) lk.until = until;
        return lk.until;
    }
}
