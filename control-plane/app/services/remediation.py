from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from app.services.drift import DriftReport, StateFact
from app.types import Source

type FindingKind = Literal["missing", "mismatch", "unexpected", "unverified"]

DEMO_HOST = "vm-a"
DEMO_SUBJECT = f"host/{DEMO_HOST}"
DEMO_KEY = "config.log_level"
_log_levels = frozenset({"debug", "info", "warning", "error"})


class RemediationRejected(ValueError):
    pass


@dataclass(frozen=True)
class FindingSelector:
    kind: FindingKind
    source: Source
    subject: str
    key: str | None = None


@dataclass(frozen=True)
class RemediationPlan:
    kind: Literal["missing", "mismatch"]
    expected: str
    actual: str | None


def plan_remediation(
    report: DriftReport, desired: Sequence[StateFact], selector: FindingSelector
) -> RemediationPlan:
    kind = selector.kind
    if kind not in ("missing", "mismatch"):
        raise RemediationRejected(f"{kind} findings cannot be remediated")

    identity = (selector.source, selector.subject, selector.key)
    target = next((fact for fact in desired if fact.identity == identity), None)
    if target is None:
        raise RemediationRejected("The current manifest does not manage this fact")
    if identity != ("ansible", DEMO_SUBJECT, DEMO_KEY):
        raise RemediationRejected("No Ansible action is configured for this fact")
    if not isinstance(target.value, str) or target.value not in _log_levels:
        raise RemediationRejected("The desired log level is unsupported")

    if kind == "missing":
        missing = next(
            (fact for fact in report.missing if fact.identity == identity), None
        )
        if missing is None:
            raise RemediationRejected("The selected finding is absent from the report")
        recorded_expected = missing.value
        actual = None
    else:
        mismatch = next(
            (
                item
                for item in report.mismatch
                if (item.source, item.subject, item.key) == identity
            ),
            None,
        )
        if mismatch is None:
            raise RemediationRejected("The selected finding is absent from the report")
        if not isinstance(mismatch.actual, str):
            raise RemediationRejected("The reported log level is not a string")
        recorded_expected = mismatch.expected
        actual = mismatch.actual

    if target.value != recorded_expected:
        raise RemediationRejected("The desired value changed since this report")
    return RemediationPlan(kind, target.value, actual)
