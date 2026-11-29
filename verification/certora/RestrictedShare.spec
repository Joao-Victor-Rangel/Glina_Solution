import "AccessControl.spec";
import "CompliantToken.spec";

definition issueDependencyInScope() returns bool = true;

function expectedIssueExtension(env e, uint256 amount) returns CompliantToken.Reason {
    return CompliantToken.Reason.OK;
}

// Regras e invariantes importados só são verificados quando usados (CVL `use`).
use invariant onlyRootAdministersRoles;
use rule grantRequiresRoot;
use rule revokeRequiresRoot;
use rule renounceRequiresSelf;
use rule reachRoleAdministration;
use rule onlyRoleAdministrationChangesMembership;

use invariant supplyEqualsAllBalances;
use invariant supplyEqualsTrackedSum;
use invariant supplyEqualsNetIssuance;
use invariant balanceHookMatchesStorage;
use invariant individualBalanceFitsSupply;
use invariant wellFormedPolicy;
use invariant effectiveLockFitsBalance;
use invariant activeRawLockPreserved;
use invariant tokenRoleIdsDistinct;
use rule revocationInvalidatesAllowance;
use rule onlyMovementRoutes;
use rule onlyMovementRoutesOnRedeem;
use rule transferChecks;
use rule delegatedChecks;
use rule issueChecks;
use rule issuePreviewEquivalence;
use rule adminRedeem;
use rule policyGovernance;
use rule pauseGovernance;
use rule reachTransfer;
use rule reachDelegatedTransfer;
use rule reachLockedIssue;
use rule reachRestrictedRedeem;
use rule reachReducedCap;
use rule reachPauseAndResume;
use rule tokenGovernanceRoutes;
use rule approveWritesOnlyChosenAllowance;
use rule delegatedAllowanceDebit;
use rule reachIssuePreviewWithoutRole;
use rule reachTruncatedIssueDeadline;
use rule reachIsolatedPauseRole;
use rule reachIsolatedPolicyRole;
