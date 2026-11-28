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
rule grantRequiresRoot(env e, bytes32 role, address account) {
    require e.msg.value == 0;
    requireInvariant onlyRootAdministersRoles(role);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    grantRole@withrevert(e, role, account);
    assert !lastReverted <=> root;
    assert root => hasRole(role, account);
}

// SPEC 3.3 Governanca.
rule revokeRequiresRoot(env e, bytes32 role, address account) {
    require e.msg.value == 0;
    requireInvariant onlyRootAdministersRoles(role);
    bool root = hasRole(DEFAULT_ADMIN_ROLE(), e.msg.sender);
    revokeRole@withrevert(e, role, account);
    assert !lastReverted <=> root;
    assert root => !hasRole(role, account);
}

// SPEC 3.3 Governanca.
rule renounceRequiresSelf(env e, bytes32 role, address account) {
    require e.msg.value == 0;
    renounceRole@withrevert(e, role, account);
    assert !lastReverted <=> e.msg.sender == account;
    assert e.msg.sender == account => !hasRole(role, account);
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
