import "AccessControl.spec";
import "CompliantToken.spec";

definition issueDependencyInScope() returns bool = true;

function expectedIssueExtension(env e, uint256 amount) returns CompliantToken.Reason {
    return CompliantToken.Reason.OK;
}
