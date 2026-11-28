from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from pydantic import JsonValue

from app.models.evidence import Category, Verdict


@dataclass(frozen=True)
class Evidence:
    category: Category
    subject: str
    status: Verdict
    detail: dict[str, JsonValue]


class EvidenceUnavailable(ValueError):
    pass


def vulnerabilities(
    raw: dict[str, Any],
    image_id: str,
    config_digest: str,
    scanned_at: datetime,
    critical_limit: int,
) -> list[Evidence]:
    metadata = raw.get("Metadata", {})
    if raw.get("SchemaVersion") != 2 or metadata.get("ImageID") != config_digest:
        raise EvidenceUnavailable("Trivy output did not identify the requested image")
    results = raw.get("Results")
    if not isinstance(results, list) or not results:
        raise EvidenceUnavailable("Trivy returned no scan targets")
    counts = dict.fromkeys(("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"), 0)
    for target in results:
        for item in target.get("Vulnerabilities") or []:
            severity = item.get("Severity")
            counts[severity if severity in counts else "UNKNOWN"] += 1
    return [
        Evidence(
            "vulnerability",
            image_id,
            "fail" if counts["CRITICAL"] > critical_limit else "pass",
            {
                "severity_counts": {**counts},
                "image_config_digest": config_digest,
                "critical_limit": critical_limit,
                "scanned_at": scanned_at.isoformat(),
                "targets": [target["Target"] for target in results],
            },
        )
    ]


def _name(resource: dict[str, Any]) -> str:
    return str(resource["metadata"]["name"])


def _namespace(resource: dict[str, Any]) -> str | None:
    namespace = resource["metadata"].get("namespace")
    return str(namespace) if namespace is not None else None


def _wildcard(rule: dict[str, Any]) -> bool:
    return "*" in rule.get("verbs", []) or any(
        resource == "*" or resource.startswith("*/")
        for resource in rule.get("resources", [])
    )


def _includes_default_service_accounts(
    subject: dict[str, Any], binding_namespace: str | None
) -> bool:
    if subject["kind"] == "ServiceAccount":
        return (subject.get("namespace") or binding_namespace) == "default"
    if subject["kind"] == "User":
        prefix, _, name = subject["name"].rpartition(":")
        return prefix == "system:serviceaccount:default" and bool(name)
    return subject["kind"] == "Group" and subject["name"] in {
        "system:authenticated",
        "system:serviceaccounts",
        "system:serviceaccounts:default",
    }


def _reads_secrets(rule: dict[str, Any]) -> bool:
    return (
        "secrets" in rule.get("resources", [])
        and bool({"", "*"}.intersection(rule.get("apiGroups", [])))
        and bool({"get", "list", "watch"}.intersection(rule.get("verbs", [])))
    )


def rbac(roles: list[dict[str, Any]], bindings: list[dict[str, Any]]) -> list[Evidence]:
    index = {(_namespace(role), _name(role)): role for role in roles}
    findings = []
    for binding in bindings:
        reference = binding["roleRef"]
        namespace = _namespace(binding)
        cluster_role = reference["kind"] == "ClusterRole"
        role_scope = None if cluster_role else namespace
        cluster_admin = cluster_role and reference["name"] == "cluster-admin"
        built_in_editor = cluster_role and reference["name"] in {"admin", "edit"}
        role = index.get((role_scope, reference["name"]))
        binding_name = f"{namespace or 'cluster'}/{_name(binding)}"
        if role is None:
            findings.append(
                Evidence(
                    "rbac",
                    binding_name,
                    "unknown",
                    {
                        "role_ref": reference,
                        "reason": "Referenced role was absent",
                    },
                )
            )
            continue
        for subject in binding.get("subjects") or []:
            if (
                namespace is None
                and cluster_admin
                and subject["kind"] == "Group"
                and subject["name"] == "system:masters"
            ):
                continue
            default_accounts = _includes_default_service_accounts(subject, namespace)
            for rule in role.get("rules") or []:
                default_sa_grant = default_accounts and (
                    built_in_editor or _reads_secrets(rule)
                )
                if _wildcard(rule) or cluster_admin or default_sa_grant:
                    findings.append(
                        Evidence(
                            "rbac",
                            binding_name,
                            "fail",
                            {
                                "role_ref": reference,
                                "subject": subject,
                                "rule": rule,
                            },
                        )
                    )
    return findings or [
        Evidence("rbac", "bindings", "pass", {"bindings_checked": len(bindings)})
    ]


def _selector_matches(selector: dict[str, Any], labels: dict[str, str]) -> bool:
    if any(
        labels.get(key) != value
        for key, value in selector.get("matchLabels", {}).items()
    ):
        return False
    for expression in selector.get("matchExpressions", []):
        key = expression["key"]
        values = expression.get("values", [])
        match expression["operator"]:
            case "In" if labels.get(key) in values:
                continue
            case "NotIn" if labels.get(key) not in values:
                continue
            case "Exists" if key in labels:
                continue
            case "DoesNotExist" if key not in labels:
                continue
            case _:
                return False
    return True


def network_policy(
    namespaces: list[dict[str, Any]],
    pods: list[dict[str, Any]],
    policies: list[dict[str, Any]],
) -> list[Evidence]:
    by_namespace: dict[str | None, list[dict[str, Any]]] = {}
    for policy in policies:
        by_namespace.setdefault(_namespace(policy), []).append(policy)
    items = [
        Evidence(
            "network_policy",
            f"namespace/{_name(namespace)}",
            "warn",
            {
                "reason": "No standard NetworkPolicy objects",
            },
        )
        for namespace in namespaces
        if _name(namespace) not in by_namespace
    ]
    for pod in pods:
        namespace = _namespace(pod)
        labels = pod["metadata"].get("labels") or {}
        selected: dict[str, list[str]] = {"Ingress": [], "Egress": []}
        for policy in by_namespace.get(namespace, []):
            spec = policy["spec"]
            if not _selector_matches(spec["podSelector"], labels):
                continue
            types = spec.get("policyTypes") or (
                ["Ingress", "Egress"] if spec.get("egress") else ["Ingress"]
            )
            for direction in types:
                selected[direction].append(_name(policy))
        items.append(
            Evidence(
                "network_policy",
                f"pod/{namespace}/{_name(pod)}",
                "pass" if all(selected.values()) else "warn",
                {
                    "ingress_policy_names": [*sorted(selected["Ingress"])],
                    "egress_policy_names": [*sorted(selected["Egress"])],
                },
            )
        )
    return items


def certificate(subject: str, pem: bytes, observed_at: datetime) -> Evidence:
    certs = x509.load_pem_x509_certificates(pem)
    expires = min(cert.not_valid_after_utc for cert in certs)
    remaining = expires - observed_at.astimezone(UTC)
    status: Verdict = "pass"
    if remaining < timedelta(days=7):
        status = "fail"
    elif remaining <= timedelta(days=30):
        status = "warn"
    return Evidence(
        "certificate",
        subject,
        status,
        {
            "expires_at": expires.isoformat(),
            "days_remaining": round(remaining / timedelta(days=1), 4),
            "sha256_fingerprints": [
                cert.fingerprint(hashes.SHA256()).hex() for cert in certs
            ],
        },
    )


def retention(raw: dict[str, Any], phase: Literal["verified", "migrated"]) -> Evidence:
    return Evidence(
        "retention",
        str(raw["hot_key"]),
        "pass" if phase == "migrated" else "warn",
        {
            "phase": phase,
            "hot_key": raw["hot_key"],
            "cold_key": raw["cold_key"],
            "sha256": raw["sha256"],
            "bytes": raw["bytes"],
            "verified_at": raw["verified_at"],
            "migrated_at": raw.get("migrated_at"),
        },
    )
