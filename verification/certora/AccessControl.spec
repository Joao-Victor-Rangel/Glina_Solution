// SPEC 3.3 Governanca, 4.1: AccessControl 5.6.1, em cada contrato primario.
methods {
    function DEFAULT_ADMIN_ROLE() external returns (bytes32) envfree;
    function getRoleAdmin(bytes32) external returns (bytes32) envfree;
    function hasRole(bytes32,address) external returns (bool) envfree;
}

// SPEC 3.1/3.3 Governanca: nenhum contrato expõe _setRoleAdmin.
invariant onlyRootAdministersRoles(bytes32 role)
    getRoleAdmin(role) == DEFAULT_ADMIN_ROLE();

// SPEC 3.3 Governanca: concessão, revogação e renúncia são operações distintas.
rule grantRequiresRoot(env e, bytes32 role, address account, bytes32 otherRole, address otherAccount) {
    require role != otherRole || account != otherAccount;
    bool prior = hasRole(otherRole, otherAccount);
    require e.msg.value == 0;
    requireInvariant onlyRootAdministersRoles(role);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    grantRole@withrevert(e, role, account);
    assert !lastReverted <=> root;
    assert root => hasRole(role, account);
    assert hasRole(otherRole, otherAccount) == prior;
}

// SPEC 3.3 Governanca.
rule revokeRequiresRoot(env e, bytes32 role, address account, bytes32 otherRole, address otherAccount) {
    require role != otherRole || account != otherAccount;
    bool prior = hasRole(otherRole, otherAccount);
    require e.msg.value == 0;
    requireInvariant onlyRootAdministersRoles(role);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    revokeRole@withrevert(e, role, account);
    assert !lastReverted <=> root;
    assert root => !hasRole(role, account);
    assert hasRole(otherRole, otherAccount) == prior;
}

// SPEC 3.3 Governanca.
rule renounceRequiresSelf(env e, bytes32 role, address account, bytes32 otherRole, address otherAccount) {
    require role != otherRole || account != otherAccount;
    bool prior = hasRole(otherRole, otherAccount);
    require e.msg.value == 0;
    renounceRole@withrevert(e, role, account);
    assert !lastReverted <=> e.msg.sender == account;
    assert e.msg.sender == account => !hasRole(role, account);
    assert hasRole(otherRole, otherAccount) == prior;
}

// SPEC 3.3/10.2: testemunhas de concessão, revogação e renúncia.
rule reachRoleAdministration(env root, env member, env outsider, bytes32 role) {
    requireInvariant onlyRootAdministersRoles(role);
    require root.msg.sender != member.msg.sender && role != DEFAULT_ADMIN_ROLE();
    require !hasRole(role, member.msg.sender);
    require !hasRole(DEFAULT_ADMIN_ROLE(), outsider.msg.sender);
    grantRole@withrevert(outsider, role, member.msg.sender);
    require lastReverted;
    grantRole(root, role, member.msg.sender);
    require hasRole(role, member.msg.sender);
    revokeRole(root, role, member.msg.sender);
    require !hasRole(role, member.msg.sender);
    grantRole(root, role, member.msg.sender);
    renounceRole(member, role, member.msg.sender);
    satisfy !hasRole(role, member.msg.sender);
}

// Funções view não escrevem estado e ficam fora.
rule onlyRoleAdministrationChangesMembership(method f, env e, calldataarg args, bytes32 role, address account) filtered {
    f -> !f.isView
} {
    requireInvariant onlyRootAdministersRoles(role);
    bool before = hasRole(role, account);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    f@withrevert(e, args);
    bool success = !lastReverted;
    bool after = hasRole(role, account);
    assert !before && after => success && root && f.selector == sig:grantRole(bytes32,address).selector;
    assert before && !after => success && ((root && f.selector == sig:revokeRole(bytes32,address).selector) ||
        (account == e.msg.sender && f.selector == sig:renounceRole(bytes32,address).selector));
}
