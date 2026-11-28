import json
import subprocess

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


def check_report(mismatches: list[dict[str, str | int]]) -> None:
    subprocess.run(["make", "collect"], check=True)
    response = subprocess.check_output(
        ["make", "--no-print-directory", "drift"], text=True
    )
    evaluation = json.loads(response)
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
