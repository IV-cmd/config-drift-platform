from app.services.drift import (
    DriftReport,
    Mismatch,
    Snapshot,
    StateFact,
    UnverifiedSubject,
    compare,
    compare_snapshots,
)


def test_classifies_drift_only_for_managed_subjects() -> None:
    missing = StateFact("k8s", "deployment/default/web", "image", "nginx")
    removed = StateFact("k8s", "deployment/default/worker", "replicas", 2)
    expected = StateFact("k8s", "deployment/default/web", "replicas", 2)
    extra = StateFact("k8s", "deployment/default/web", "extra", "enabled")
    report = compare(
        [missing, removed, expected],
        [
            StateFact("k8s", expected.subject, expected.key, 3),
            extra,
            StateFact("k8s", "deployment/default/unmanaged", "replicas", 1),
            StateFact("ansible", expected.subject, "extra", "enabled"),
        ],
    )

    assert report == DriftReport(
        missing=[missing, removed],
        mismatch=[Mismatch("k8s", expected.subject, expected.key, 2, 3)],
        unexpected=[extra],
    )


def test_identical_facts_produce_an_empty_report() -> None:
    facts = [StateFact("k8s", "cluster", "node_count", 1)]
    assert compare(facts, facts) == DriftReport()


def test_canonical_json_ignores_object_order_and_preserves_types_and_array_order() -> (
    None
):
    left = StateFact(
        "k8s", "service/default/web", "ports", [{"port": 80, "name": "web"}]
    )
    right = StateFact("k8s", left.subject, left.key, [{"name": "web", "port": 80}])
    assert compare([left], [right]) == DriftReport()

    replicas = StateFact("k8s", "deployment/default/web", "replicas", 2)
    users = StateFact("ansible", "host/vm-a", "users", ["root", "www-data"])
    report = compare(
        [replicas, users],
        [
            StateFact("k8s", replicas.subject, replicas.key, "2"),
            StateFact("ansible", users.subject, users.key, ["www-data", "root"]),
        ],
    )
    assert len(report.mismatch) == 2


def test_partial_collection_compares_completed_hosts() -> None:
    desired = [
        StateFact("ansible", "host/vm-a", "kernel", "expected"),
        StateFact("ansible", "host/vm-b", "kernel", "expected"),
    ]
    snapshot = Snapshot(
        "partial",
        [StateFact("ansible", "host/vm-a", "kernel", "observed")],
        frozenset({"host/vm-a"}),
    )
    assert compare_snapshots(desired, {"ansible": snapshot}) == DriftReport(
        mismatch=[Mismatch("ansible", "host/vm-a", "kernel", "expected", "observed")],
        unverified=[UnverifiedSubject("ansible", "host/vm-b")],
    )


def test_older_partial_run_leaves_all_managed_hosts_unverified() -> None:
    desired = [
        StateFact("ansible", "host/vm-a", "kernel", "expected"),
        StateFact("ansible", "host/vm-b", "kernel", "expected"),
    ]
    assert compare_snapshots(
        desired, {"ansible": Snapshot("partial", [])}
    ) == DriftReport(
        unverified=[
            UnverifiedSubject("ansible", "host/vm-a"),
            UnverifiedSubject("ansible", "host/vm-b"),
        ]
    )


def test_failed_and_never_collected_sources_remain_unverified() -> None:
    desired = [
        StateFact("k8s", "cluster", "node_count", 1),
        StateFact("ansible", "host/vm-a", "kernel", "expected"),
    ]
    assert compare_snapshots(desired, {"k8s": Snapshot("failed", [])}) == DriftReport(
        unverified=[
            UnverifiedSubject("ansible", "host/vm-a"),
            UnverifiedSubject("k8s", "cluster"),
        ]
    )
