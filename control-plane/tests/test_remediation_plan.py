import pytest

from app.services.drift import DriftReport, Mismatch, StateFact
from app.services.remediation import (
    DEMO_KEY,
    DEMO_SUBJECT,
    FindingKind,
    FindingSelector,
    RemediationPlan,
    RemediationRejected,
    plan_remediation,
)

desired = StateFact("ansible", DEMO_SUBJECT, DEMO_KEY, "info")
mismatch = Mismatch("ansible", DEMO_SUBJECT, DEMO_KEY, "info", "debug")


def test_plan_accepts_saved_mismatch_and_missing() -> None:
    report = DriftReport(missing=[desired], mismatch=[mismatch])
    assert plan_remediation(
        report, [desired], FindingSelector("mismatch", *desired.identity)
    ) == RemediationPlan("mismatch", "info", "debug")
    assert plan_remediation(
        report, [desired], FindingSelector("missing", *desired.identity)
    ) == RemediationPlan("missing", "info", None)


@pytest.mark.parametrize("kind", ["unexpected", "unverified"])
def test_plan_rejects_ineligible_kinds(kind: FindingKind) -> None:
    with pytest.raises(RemediationRejected, match="cannot be remediated"):
        plan_remediation(
            DriftReport(), [desired], FindingSelector(kind, *desired.identity)
        )


def test_plan_requires_current_desired_value_and_saved_finding() -> None:
    selector = FindingSelector("mismatch", *desired.identity)
    with pytest.raises(RemediationRejected, match="does not manage"):
        plan_remediation(DriftReport(mismatch=[mismatch]), [], selector)
    with pytest.raises(RemediationRejected, match="absent from the report"):
        plan_remediation(DriftReport(), [desired], selector)
    updated = StateFact(*desired.identity, "warning")
    with pytest.raises(RemediationRejected, match="desired value changed"):
        plan_remediation(DriftReport(mismatch=[mismatch]), [updated], selector)
