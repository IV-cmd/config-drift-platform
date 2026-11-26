import pytest

from app.services.ansible import host_facts
from app.services.collection import Observation


@pytest.fixture
def vm_facts() -> dict[str, object]:
    # A trimmed set of module results captured from the Debian SSH target.
    return {
        "ansible_distribution": "Debian",
        "ansible_distribution_version": "12.15",
        "ansible_kernel": "6.8.0-1060-aws",
        "getent_passwd": {
            "root": ["x", "0", "0", "root", "/root", "/bin/bash"],
            "collector": ["x", "1000", "1000", "", "/home/collector", "/bin/sh"],
        },
        "packages": {
            "openssh-server": [{"version": "1:9.2p1-2+deb12u10", "source": "apt"}],
            "python3": [{"version": "3.11.2-1+b1", "source": "apt"}],
            "base-files": [{"version": "12.4+deb12u15", "source": "apt"}],
        },
    }


def test_normalize_ansible_results(vm_facts: dict[str, object]) -> None:
    assert host_facts("vm-a", vm_facts) == [
        Observation("host/vm-a", "os_distribution", "Debian"),
        Observation("host/vm-a", "os_version", "12.15"),
        Observation("host/vm-a", "kernel", "6.8.0-1060-aws"),
        Observation("host/vm-a", "users", ["collector", "root"]),
        Observation(
            "host/vm-a", "package.openssh-server.version", ["1:9.2p1-2+deb12u10"]
        ),
        Observation("host/vm-a", "package.python3.version", ["3.11.2-1+b1"]),
    ]
