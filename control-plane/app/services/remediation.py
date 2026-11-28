import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from pydantic import JsonValue, TypeAdapter
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.drift import DriftEvaluation
from app.models.facts import Fact
from app.models.remediation import Remediation, RemediationStatus
from app.services.collection import Observation, collect
from app.services.drift import DriftReport, StateFact, compare
from app.types import Source

type FindingKind = Literal["missing", "mismatch", "unexpected", "unverified"]

DEMO_SUBJECT = "host/vm-a"
DEMO_KEY = "config.log_level"
_log_levels = frozenset({"debug", "info", "warning", "error"})
_report_type = TypeAdapter(DriftReport)
logger = logging.getLogger(__name__)


class RemediationRejected(ValueError):
    pass


class ReportNotFound(LookupError):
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


def remediate(
    engine: Engine,
    report_id: int,
    selector: FindingSelector,
    desired: Sequence[StateFact],
    read: Callable[[], list[Observation]],
    enforce: Callable[[str], str | None],
) -> Remediation:
    with Session(engine) as session:
        saved = session.get(DriftEvaluation, report_id)
        if saved is None:
            raise ReportNotFound("Drift report not found")
        plan = plan_remediation(
            _report_type.validate_python(saved.report), desired, selector
        )

    attempt = _reserve(engine, report_id, selector, plan)
    before, drift = _verify(engine, plan.expected, read)
    attempt.pre_state = before
    if drift is None:
        reason = "Preflight could not verify vm-a"
        _finish(engine, attempt, "partial", reason)
        raise RemediationRejected(reason)
    same = (
        bool(drift.missing)
        if plan.kind == "missing"
        else (bool(drift.mismatch) and drift.mismatch[0].actual == plan.actual)
    )
    if not same:
        reason = "Current state differs from the selected finding"
        _finish(engine, attempt, "failed", reason)
        raise RemediationRejected(reason)

    attempt.action_taken = "Set the demo log level via Ansible on vm-a"
    _save(engine, attempt)

    try:
        action_error = enforce(plan.expected)
    except Exception as runner_error:
        logger.warning(
            "Ansible action error for remediation %s (%s)",
            attempt.id,
            type(runner_error).__name__,
        )
        action_error = "Ansible action errored"

    after, drift = _verify(engine, plan.expected, read)
    outcome: RemediationStatus
    if drift is None:
        outcome, error = "partial", "Post-action collection could not verify vm-a"
    elif drift.missing or drift.mismatch:
        outcome, error = ("failed" if action_error else "partial"), "Drift remains"
    elif action_error:
        outcome, error = "partial", "Desired state observed after an Ansible error"
    else:
        outcome, error = "success", None
    attempt.post_state = after
    if action_error and error:
        error = f"{action_error}. {error}"
    return _finish(engine, attempt, outcome, error)


def _reserve(
    engine: Engine,
    report_id: int,
    selector: FindingSelector,
    plan: RemediationPlan,
) -> Remediation:
    attempt = Remediation(
        report_id=report_id,
        subject=selector.subject,
        finding={
            "kind": plan.kind,
            "source": selector.source,
            "subject": selector.subject,
            "key": selector.key,
            "expected": plan.expected,
            "actual": plan.actual,
        },
        status="running",
        created_at=datetime.now(UTC),
    )
    try:
        _save(engine, attempt)
    except IntegrityError as error:
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint == "uq_running_remediation_subject" or (
            str(error.orig) == "UNIQUE constraint failed: remediations.subject"
        ):
            raise RemediationRejected(
                "A remediation is already active on vm-a"
            ) from error
        raise
    return attempt


def _verify(
    engine: Engine, expected: str, read: Callable[[], list[Observation]]
) -> tuple[dict[str, JsonValue], DriftReport | None]:
    run = collect(engine, "ansible", read)
    query = select(Fact).where(
        Fact.collection_run_id == run.id,
        Fact.subject == DEMO_SUBJECT,
        Fact.key.in_((DEMO_KEY, "os_distribution")),
    )
    with Session(engine) as session:
        values = {row.key: row.value for row in session.scalars(query)}

    # A complete host always publishes os_distribution, even when its file is absent.
    verified = "os_distribution" in values and (
        run.status == "ok" or DEMO_SUBJECT in (run.completed_subjects or ())
    )
    state: dict[str, JsonValue] = {
        "collection_run_id": run.id,
        "status": run.status,
        "verified": verified,
        "present": DEMO_KEY in values if verified else None,
        "value": values.get(DEMO_KEY) if verified else None,
    }
    if not verified:
        return state, None
    observed = (
        [StateFact("ansible", DEMO_SUBJECT, DEMO_KEY, values[DEMO_KEY])]
        if DEMO_KEY in values
        else []
    )
    return state, compare(
        [StateFact("ansible", DEMO_SUBJECT, DEMO_KEY, expected)], observed
    )


def _finish(
    engine: Engine,
    attempt: Remediation,
    outcome: RemediationStatus,
    error: str | None,
) -> Remediation:
    attempt.status = outcome
    attempt.error = error
    attempt.finished_at = datetime.now(UTC)
    _save(engine, attempt)
    return attempt


def _save(engine: Engine, attempt: Remediation) -> None:
    with Session(engine, expire_on_commit=False) as session, session.begin():
        session.add(attempt)
