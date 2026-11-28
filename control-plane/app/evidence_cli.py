import json
import sys
from datetime import datetime
from functools import partial
from typing import Any

from sqlalchemy import create_engine

from app.collectors.kubernetes_evidence import (
    audit_certificates,
    audit_network_policies,
    audit_rbac,
)
from app.collectors.retention import audit_retention
from app.services.evidence import Evidence, EvidenceUnavailable, vulnerabilities
from app.services.evidence_runs import gather_evidence
from app.settings import Settings


def _scan(payload: dict[str, Any], limit: int) -> list[Evidence]:
    if "scan" not in payload:
        raise EvidenceUnavailable("Trivy image scan did not complete")
    return vulnerabilities(
        payload["scan"],
        payload["image_id"],
        payload["config_digest"],
        datetime.fromisoformat(payload["scanned_at"]),
        limit,
    )


def main() -> None:
    config = Settings()
    payload = json.load(sys.stdin)
    engine = create_engine(config.database_url)
    try:
        run = gather_evidence(
            engine,
            {
                "vulnerability": partial(_scan, payload, config.trivy_critical_limit),
                "rbac": partial(audit_rbac, config.evidence_kubeconfig),
                "network_policy": partial(
                    audit_network_policies, config.evidence_kubeconfig
                ),
                "certificate": partial(audit_certificates, config.evidence_kubeconfig),
                "retention": partial(audit_retention, config),
            },
            started_at=datetime.fromisoformat(payload["started_at"]),
        )
    finally:
        engine.dispose()
    print(
        json.dumps(
            {"id": run.id, "status": run.status, "collectors": run.collector_results}
        )
    )
    if run.status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
