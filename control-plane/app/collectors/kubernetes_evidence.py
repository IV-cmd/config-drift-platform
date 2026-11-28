from base64 import b64decode
from datetime import UTC, datetime
from pathlib import Path

from kubernetes import client

from app.collectors.k8s import _items, kubernetes_configuration
from app.services.evidence import (
    Evidence,
    EvidenceUnavailable,
    certificate,
    network_policy,
    rbac,
)

_timeout = (3, 15)


def audit_rbac(kubeconfig: str | None) -> list[Evidence]:
    with client.ApiClient(kubernetes_configuration(kubeconfig)) as api:
        resources = client.RbacAuthorizationV1Api(api)
        roles = _items(api, resources.list_cluster_role) + _items(
            api, resources.list_role_for_all_namespaces
        )
        bindings = _items(api, resources.list_cluster_role_binding) + _items(
            api, resources.list_role_binding_for_all_namespaces
        )
    return rbac(roles, bindings)


def audit_network_policies(kubeconfig: str | None) -> list[Evidence]:
    with client.ApiClient(kubernetes_configuration(kubeconfig)) as api:
        core = client.CoreV1Api(api)
        namespaces = _items(api, core.list_namespace)
        pods = _items(api, core.list_pod_for_all_namespaces)
        policies = _items(
            api, client.NetworkingV1Api(api).list_network_policy_for_all_namespaces
        )
        groups = client.ApisApi(api).get_api_versions(_request_timeout=_timeout).groups
    cilium = next((group for group in groups if group.name == "cilium.io"), None)
    reason = "Cilium API group was absent"
    if cilium is not None:
        reason = "Cilium API present. This run checks standard NetworkPolicy selectors"
    return [
        *network_policy(namespaces, pods, policies),
        Evidence("network_policy", "cilium.io", "unknown", {"reason": reason}),
    ]


def audit_certificates(kubeconfig: str | None) -> list[Evidence]:
    configuration = kubernetes_configuration(kubeconfig)
    now = datetime.now(UTC)
    with client.ApiClient(configuration) as api:
        secret = client.CoreV1Api(api).read_namespaced_secret(
            "demo-tls", "evidence-demo", _request_timeout=_timeout
        )
    if secret.type != "kubernetes.io/tls":
        raise EvidenceUnavailable("The configured Secret was not a TLS Secret")
    return [
        certificate(
            "secret/evidence-demo/demo-tls",
            b64decode(secret.data["tls.crt"], validate=True),
            now,
        ),
        certificate(
            "platform/kubernetes-ca", Path(configuration.ssl_ca_cert).read_bytes(), now
        ),
    ]
