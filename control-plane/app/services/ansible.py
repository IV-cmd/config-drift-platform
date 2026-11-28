from base64 import b64decode
from typing import Any

from app.services.collection import Observation

PACKAGES = ("openssh-server", "python3")


def host_facts(host: str, raw: dict[str, Any]) -> list[Observation]:
    subject = f"host/{host}"
    facts = [
        Observation(subject, "os_distribution", raw["ansible_distribution"]),
        Observation(subject, "os_version", raw["ansible_distribution_version"]),
        Observation(subject, "kernel", raw["ansible_kernel"]),
        Observation(subject, "users", sorted(raw["getent_passwd"])),
    ]
    for package in PACKAGES:
        versions = sorted(
            {item["version"] for item in raw["packages"].get(package, [])}
        )
        if versions:
            facts.append(
                Observation(subject, f"package.{package}.version", list(versions))
            )
    if "demo_log_level_b64" in raw:
        content = b64decode(raw["demo_log_level_b64"], validate=True).decode()
        facts.append(
            Observation(subject, "config.log_level", content.removesuffix("\n"))
        )
    return facts
