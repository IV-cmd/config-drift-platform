import json
import subprocess
from urllib.request import urlopen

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
            "kind-config-drift",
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
        ["make", "--silent", "--no-print-directory", "collect"],
        stdout=subprocess.PIPE,
        text=True,
    )
    print(result.stdout, end="", flush=True)
    result.check_returncode()
    runs = [json.loads(line) for line in result.stdout.splitlines()]
    return {run["source"]: run["id"] for run in runs}


def check_ssh_subjects(run_id: int) -> None:
    params = f"source=ansible&collection_run_id={run_id}"
    url = f"http://127.0.0.1:8000/api/v1/facts?{params}"
    with urlopen(url, timeout=10) as response:
        subjects = {fact["subject"] for fact in json.load(response)}
    if subjects != {"host/vm-a", "host/vm-b"}:
        raise SystemExit(
            f"Expected vm-a and vm-b in Ansible run {run_id}. Found {sorted(subjects)}"
        )
    print(f"Ansible run {run_id} recorded facts from vm-a and vm-b", flush=True)


def check_report(mismatches: list[dict[str, str | int]]) -> None:
    runs = collect()
    check_ssh_subjects(runs["ansible"])
    response = subprocess.check_output(
        ["make", "--no-print-directory", "drift"], text=True
    )
    evaluation = json.loads(response)
    if evaluation["sources"]["k8s"]["snapshot_id"] != runs["k8s"]:
        raise SystemExit(f"Report used a different Kubernetes snapshot: {response}")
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


def main() -> None:
    check_report([])
    try:
        scale(3)
        check_report([_replica_mismatch])
    finally:
        scale(2)
    check_report([])


if __name__ == "__main__":
    main()
