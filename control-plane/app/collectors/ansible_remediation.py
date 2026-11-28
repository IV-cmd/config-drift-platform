from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from ansible_runner import run


def enforce_log_level(playbook: Path, inventory: Path, desired: str) -> str | None:
    processed: set[str] = set()

    def capture(event: dict[str, Any]) -> bool:
        if event["event"] == "playbook_on_stats":
            processed.update(event["event_data"].get("processed", {}))
        return False

    with TemporaryDirectory() as directory:
        runner = run(
            private_data_dir=directory,
            project_dir=str(playbook.resolve().parent),
            playbook=playbook.name,
            inventory=str(inventory.resolve()),
            limit="vm-a",
            extravars={"demo_log_level": desired},
            event_handler=capture,
            envvars={"ANSIBLE_HOST_KEY_CHECKING": "True"},
            quiet=True,
            timeout=60,
        )
    if runner.rc != 0 or processed != {"vm-a"}:
        return f"Ansible did not complete the vm-a action ({runner.status})"
    return None
