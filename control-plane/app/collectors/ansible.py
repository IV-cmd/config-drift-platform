from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from ansible_runner import run

from app.services.ansible import host_facts
from app.services.collection import CollectionError, Observation


def collect_ansible(playbook: Path | None, inventory: Path | None) -> list[Observation]:
    if playbook is None or inventory is None:
        raise CollectionError("Set ANSIBLE_PLAYBOOK and ANSIBLE_INVENTORY")

    gathered: dict[str, dict[str, Any]] = {}
    errors: dict[str, str] = {}
    processed: set[str] = set()

    def capture(event: dict[str, Any]) -> bool:
        data = event.get("event_data", {})
        result = data.get("res", {})
        match event["event"]:
            case "runner_on_ok":
                gathered.setdefault(data["host"], {}).update(
                    result.get("ansible_facts", {})
                )
            case "runner_on_failed" | "runner_on_unreachable":
                message = " ".join(str(result.get("msg", event["event"])).split())
                errors[data["host"]] = message[:240]
            case "playbook_on_stats":
                processed.update(data.get("processed", {}))
        return False

    with TemporaryDirectory() as directory:
        runner = run(
            private_data_dir=directory,
            project_dir=str(playbook.resolve().parent),
            playbook=playbook.name,
            inventory=str(inventory.resolve()),
            event_handler=capture,
            envvars={"ANSIBLE_HOST_KEY_CHECKING": "True"},
            quiet=True,
            timeout=60,
        )

    if errors:
        summary = ", ".join(
            f"{host}: {error}" for host, error in sorted(errors.items())
        )
        raise CollectionError(
            summary, status="partial" if processed - errors.keys() else "failed"
        )
    if runner.rc != 0 or not processed:
        raise CollectionError(
            f"Ansible returned no complete inventory run ({runner.status})"
        )

    return [
        fact for host in sorted(processed) for fact in host_facts(host, gathered[host])
    ]
