from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.x509.oid import NameOID

from app.services.evidence import certificate, network_policy, rbac, vulnerabilities


@pytest.mark.parametrize(
    ("remaining", "status"),
    [
        (timedelta(days=30, seconds=1), "pass"),
        (timedelta(days=30), "warn"),
        (timedelta(days=30, seconds=-1), "warn"),
        (timedelta(days=29), "warn"),
        (timedelta(days=7, seconds=1), "warn"),
        (timedelta(days=7), "warn"),
        (timedelta(days=7, seconds=-1), "fail"),
        (timedelta(seconds=-1), "fail"),
    ],
)
def test_certificate_expiry_boundaries(remaining: timedelta, status: str) -> None:
    now = datetime(2026, 10, 1, tzinfo=UTC)
    key = ed25519.Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + remaining)
        .sign(key, None)
    )
    assert (
        certificate("test", cert.public_bytes(serialization.Encoding.PEM), now).status
        == status
    )


def test_trivy_counts_critical_and_high() -> None:
    items = vulnerabilities(
        {
            "SchemaVersion": 2,
            "Metadata": {"ImageID": "sha256:test"},
            "Results": [
                {"Target": "os", "Vulnerabilities": [{"Severity": "HIGH"}]},
                {"Target": "python", "Vulnerabilities": [{"Severity": "CRITICAL"}]},
            ],
        },
        "sha256:docker-id",
        "sha256:test",
        datetime(2026, 10, 1, tzinfo=UTC),
        0,
    )
    assert items[0].status == "fail"
    assert items[0].detail["severity_counts"] == {
        "CRITICAL": 1,
        "HIGH": 1,
        "MEDIUM": 0,
        "LOW": 0,
        "UNKNOWN": 0,
    }


def test_rbac_resolves_cluster_role_used_by_namespaced_binding() -> None:
    rule = {"verbs": ["*"], "resources": ["secrets"]}
    role = {"metadata": {"name": "elevated"}, "rules": [rule]}
    account = {"kind": "ServiceAccount", "namespace": "default", "name": "app"}
    binding = {
        "metadata": {"namespace": "other", "name": "example"},
        "roleRef": {"kind": "ClusterRole", "name": "elevated"},
        "subjects": [account],
    }
    (item,) = rbac([role], [binding])
    assert (item.subject, item.status) == ("other/example", "fail")
    assert item.detail["rule"] == rule
    assert item.detail["subject"] == account


@pytest.mark.parametrize(
    ("kind", "name", "resource", "group", "status"),
    [
        ("Role", "viewer", "*/scale", "viewers", "fail"),
        ("ClusterRole", "edit", "pods", "system:serviceaccounts:default", "fail"),
        ("ClusterRole", "edit", "pods", "system:serviceaccounts", "fail"),
        ("ClusterRole", "edit", "pods", "system:serviceaccounts:other", "pass"),
        ("Role", "edit", "pods", "system:serviceaccounts:default", "pass"),
        ("Role", "cluster-admin", "pods", "system:serviceaccounts:default", "pass"),
    ],
)
def test_rbac_distinguishes_role_scope_and_group_grants(
    kind: str, name: str, resource: str, group: str, status: str
) -> None:
    rule = {"verbs": ["get"], "resources": [resource]}
    role = {
        "metadata": {"name": name, "namespace": "lab" if kind == "Role" else None},
        "rules": [rule],
    }
    subject = {"kind": "Group", "name": group}
    binding = {
        "metadata": {"name": "grant", "namespace": "lab"},
        "roleRef": {"kind": kind, "name": name},
        "subjects": [subject],
    }
    (item,) = rbac([role], [binding])
    assert item.status == status
    if status == "fail":
        assert item.detail["rule"] == rule
        assert item.detail["subject"] == subject


@pytest.mark.parametrize(
    "account",
    [
        {"kind": "ServiceAccount", "namespace": "default", "name": "app"},
        {"kind": "User", "name": "system:serviceaccount:default:app"},
        {"kind": "Group", "name": "system:authenticated"},
    ],
)
def test_rbac_flags_namespaced_secret_reads_granted_to_default_account(
    account: dict[str, str],
) -> None:
    binding = {
        "metadata": {"name": "grant", "namespace": "lab"},
        "roleRef": {"kind": "Role", "name": "reader"},
        "subjects": [account],
    }
    role = {
        "metadata": {"name": "reader", "namespace": "lab"},
        "rules": [
            {"apiGroups": ["example.io"], "resources": ["secrets"], "verbs": ["list"]},
            {"apiGroups": [""], "resources": ["secrets"], "verbs": ["list"]},
        ],
    }
    (item,) = rbac([role], [binding])
    assert item.status == "fail"
    assert item.detail["rule"] == role["rules"][1]
    assert item.detail["subject"] == account


def test_network_policy_covers_selected_pods_only() -> None:
    def pod(name: str, app: str) -> dict[str, object]:
        return {"metadata": {"namespace": "lab", "name": name, "labels": {"app": app}}}

    policy = {
        "metadata": {"namespace": "lab", "name": "matching"},
        "spec": {
            "podSelector": {"matchLabels": {"app": "web"}},
            "policyTypes": ["Ingress"],
        },
    }
    items = network_policy(
        [{"metadata": {"name": "lab"}}],
        [pod("web", "web"), pod("client", "client")],
        [policy],
    )
    assert items[0].detail == {
        "ingress_policy_names": ["matching"],
        "egress_policy_names": [],
    }
    assert items[1].detail == {"ingress_policy_names": [], "egress_policy_names": []}
