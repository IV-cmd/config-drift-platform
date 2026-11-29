import json
import os
import subprocess
from urllib.request import urlopen

make = ("make", "--silent", "--no-print-directory")
api = "http://127.0.0.1:8000/api/v1"

_replica_mismatch = {
    "source": "k8s",
    "subject": "deployment/default/drift-demo",
    "key": "replicas",
    "expected": 2,
    "actual": 3,
}


def scale(replicas: int) -> None:
    subprocess.run(
        [
            "kubectl",
            "--context",
            f"kind-{os.environ.get('KIND_CLUSTER_NAME', 'config-drift')}",
            "--namespace",
            "default",
            "scale",
            "deployment/drift-demo",
            f"--replicas={replicas}",
        ],
        check=True,
    )


def collect() -> dict[str, int]:
    result = subprocess.run(
        [*make, "collect"],
        stdout=subprocess.PIPE,
        text=True,
    )
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    runs = [json.loads(line) for line in result.stdout.splitlines()]
    return {run["source"]: run["id"] for run in runs}


def ssh_facts(run_id: int) -> list[dict]:
    with urlopen(
        f"{api}/facts?source=ansible&collection_run_id={run_id}", timeout=10
    ) as response:
        return json.load(response)


def check_ssh_subjects(run_id: int) -> None:
    subjects = {fact["subject"] for fact in ssh_facts(run_id)}
    if subjects != {"host/vm-a", "host/vm-b"}:
        raise SystemExit(
            f"Expected vm-a and vm-b in Ansible run {run_id}. Found {sorted(subjects)}"
        )
    print(f"Ansible run {run_id} recorded facts from vm-a and vm-b", flush=True)


def check_report(
    runs: dict[str, int],
    mismatches: list[dict[str, str | int]],
    *,
    ansible_managed: bool = False,
) -> dict:
    check_ssh_subjects(runs["ansible"])
    response = subprocess.check_output([*make, "drift"], text=True)
    evaluation = json.loads(response)
    for source, run_id in runs.items():
        coverage = evaluation["sources"][source]
        snapshot = run_id if source == "k8s" or ansible_managed else None
        if coverage["latest_run_id"] != run_id or coverage["snapshot_id"] != snapshot:
            raise SystemExit(f"Report used a different {source} snapshot: {response}")
    expected = {
        "missing": [],
        "mismatch": mismatches,
        "unexpected": [],
        "unverified": [],
    }
    expected_json = json.dumps(expected, sort_keys=True)
    if json.dumps(evaluation["report"], sort_keys=True) != expected_json:
        raise SystemExit(f"Expected {expected_json}\nReceived {response.strip()}")
    print(f"Report {evaluation['id']} matched {expected_json}", flush=True)
    return evaluation


def main() -> None:
    check_report(collect(), [])
    try:
        scale(3)
        check_report(collect(), [_replica_mismatch])
    finally:
        scale(2)
    check_report(collect(), [])


if __name__ == "__main__":
    main()
