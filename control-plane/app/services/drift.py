from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from json import dumps

from pydantic import JsonValue

from app.types import RunStatus, Source


@dataclass(frozen=True)
class StateFact:
    source: Source
    subject: str
    key: str
    value: JsonValue

    @property
    def identity(self) -> tuple[Source, str, str]:
        return (self.source, self.subject, self.key)


@dataclass(frozen=True)
class Mismatch:
    source: Source
    subject: str
    key: str
    expected: JsonValue
    actual: JsonValue


@dataclass(frozen=True)
class UnverifiedSubject:
    source: Source
    subject: str


@dataclass(frozen=True)
class DriftReport:
    missing: list[StateFact] = field(default_factory=list)
    mismatch: list[Mismatch] = field(default_factory=list)
    unexpected: list[StateFact] = field(default_factory=list)
    unverified: list[UnverifiedSubject] = field(default_factory=list)


@dataclass(frozen=True)
class Snapshot:
    status: RunStatus
    facts: Sequence[StateFact]
    completed_subjects: frozenset[str] = frozenset()


def _canonical_json(value: JsonValue) -> str:
    return dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def compare(desired: Sequence[StateFact], facts: Sequence[StateFact]) -> DriftReport:
    expected = {fact.identity: fact for fact in desired}
    observed = {fact.identity: fact for fact in facts}
    managed = {(fact.source, fact.subject) for fact in desired}
    missing = [expected[key] for key in sorted(expected.keys() - observed.keys())]
    mismatch = [
        Mismatch(*key, expected[key].value, observed[key].value)
        for key in sorted(expected.keys() & observed.keys())
        if _canonical_json(expected[key].value) != _canonical_json(observed[key].value)
    ]
    unexpected = [
        observed[key]
        for key in sorted(observed.keys() - expected.keys())
        if (key[0], key[1]) in managed
    ]
    return DriftReport(missing, mismatch, unexpected)


def compare_snapshots(
    desired: Sequence[StateFact], snapshots: Mapping[Source, Snapshot]
) -> DriftReport:
    checked = []
    unverified = set()
    for fact in desired:
        if _covered(snapshots.get(fact.source), fact.subject):
            checked.append(fact)
        else:
            unverified.add((fact.source, fact.subject))

    facts = [
        fact
        for snapshot in snapshots.values()
        for fact in snapshot.facts
        if _covered(snapshot, fact.subject)
    ]
    return replace(
        compare(checked, facts),
        unverified=[UnverifiedSubject(*subject) for subject in sorted(unverified)],
    )


def _covered(snapshot: Snapshot | None, subject: str) -> bool:
    return snapshot is not None and (
        snapshot.status == "ok"
        or (snapshot.status == "partial" and subject in snapshot.completed_subjects)
    )
