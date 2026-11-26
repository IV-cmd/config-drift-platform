from typing import Any

from app.services.collection import Observation


def deployment_facts(raw: dict[str, Any]) -> list[Observation]:
    metadata, spec = raw["metadata"], raw["spec"]
    subject = f"deployment/{metadata['namespace']}/{metadata['name']}"
    return [
        Observation(subject, "replicas", spec["replicas"]),
        Observation(subject, "labels", metadata.get("labels") or {}),
        *(
            Observation(
                subject, f"container.{container['name']}.image", container["image"]
            )
            for container in spec["template"]["spec"]["containers"]
        ),
    ]


def service_facts(raw: dict[str, Any]) -> list[Observation]:
    metadata, spec = raw["metadata"], raw["spec"]
    subject = f"service/{metadata['namespace']}/{metadata['name']}"
    ports = sorted(
        spec.get("ports") or [],
        key=lambda port: (port["port"], port.get("protocol", ""), port.get("name", "")),
    )
    return [
        Observation(subject, "type", spec["type"]),
        Observation(subject, "ports", ports),
    ]


def namespace_facts(raw: dict[str, Any]) -> list[Observation]:
    return [
        Observation(
            f"namespace/{raw['metadata']['name']}", "phase", raw["status"]["phase"]
        )
    ]


def node_facts(raw: dict[str, Any]) -> list[Observation]:
    subject = f"node/{raw['metadata']['name']}"
    status = raw.get("status") or {}
    facts = []
    version = (status.get("nodeInfo") or {}).get("kubeletVersion")
    if version is not None:
        facts.append(Observation(subject, "kubelet_version", version))
    for condition in status.get("conditions") or []:
        if condition["type"] == "Ready":
            facts.append(Observation(subject, "ready", condition["status"]))
            break
    return facts
