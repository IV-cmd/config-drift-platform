from collections.abc import Callable
from typing import Any, cast

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException
from urllib3.exceptions import HTTPError

from app.services.collection import CollectionError, Observation
from app.services.kubernetes import (
    deployment_facts,
    namespace_facts,
    node_facts,
    service_facts,
)


def collect_kubernetes(kubeconfig: str | None) -> list[Observation]:
    try:
        with client.ApiClient(kubernetes_configuration(kubeconfig)) as api:
            return _read_facts(api)
    except ApiException as error:
        raise CollectionError(
            f"Kubernetes API returned {error.status}: {error.reason}"
        ) from error
    except (ConfigException, HTTPError, OSError) as error:
        raise CollectionError(
            f"Kubernetes collection failed: {str(error)[:300]}"
        ) from error


def kubernetes_configuration(kubeconfig: str | None) -> client.Configuration:
    configuration = client.Configuration()
    if kubeconfig:
        config.load_kube_config(
            config_file=kubeconfig, client_configuration=configuration
        )
    else:
        config.load_incluster_config(client_configuration=configuration)
    return configuration


def _read_facts(api: client.ApiClient) -> list[Observation]:
    core = client.CoreV1Api(api)
    apps = client.AppsV1Api(api)
    facts: list[Observation] = []
    for fetch, normalize in (
        (apps.list_deployment_for_all_namespaces, deployment_facts),
        (core.list_service_for_all_namespaces, service_facts),
        (core.list_namespace, namespace_facts),
    ):
        for raw in _items(api, fetch):
            facts.extend(normalize(raw))

    nodes = _items(api, core.list_node)
    facts.append(Observation("cluster", "node_count", len(nodes)))
    for raw in nodes:
        facts.extend(node_facts(raw))
    return facts


def _items(api: client.ApiClient, fetch: Callable[..., Any]) -> list[dict[str, Any]]:
    response = api.sanitize_for_serialization(fetch(_request_timeout=(3, 15)))
    return cast(list[dict[str, Any]], response["items"])
