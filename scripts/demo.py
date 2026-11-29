import json
import os
import subprocess
from pathlib import Path
from tempfile import mkdtemp
from urllib.request import urlopen

from drift_smoke import api, check_report, collect, make, ssh_facts

_mismatch = {
    "source": "ansible",
    "subject": "host/vm-a",
    "key": "config.log_level",
    "expected": "info",
    "actual": "debug",
}


def set_demo_log_level(level: str) -> None:
    subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            "deploy/.env.platform",
            "-f",
            "deploy/docker-compose.yml",
            "-f",
            "deploy/collect.compose.yml",
            "exec",
            "-T",
            "--user",
            "collector",
            "vm-a",
            "sh",
            "-ec",
            'printf "%s\\n" "$1" > /home/collector/demo-log-level.conf',
            "sh",
            level,
        ],
        check=True,
    )


def add_host_baseline(manifest: Path, run_id: int) -> None:
    entries = [
        "- "
        + json.dumps({key: fact[key] for key in ("source", "subject", "key", "value")})
        for fact in ssh_facts(run_id)
        if fact["subject"] == _mismatch["subject"] and fact["key"] != _mismatch["key"]
    ]
    # Edit the bind-mounted file in place. The two checked-in baselines supply
    # the Kubernetes values and the desired VM log level.
    with manifest.open("a") as output:
        output.write("\n".join(entries) + "\n")


def main() -> None:
    output = Path("demo-output")
    output.mkdir(exist_ok=True)
    run_dir = Path(mkdtemp(prefix="run-", dir=output))
    manifest = run_dir / "desired-state.yml"
    manifest.write_text(
        Path("deploy/desired-state.yml").read_text()
        + Path("deploy/remediation-demo.yml").read_text()
    )
    subprocess.run(
        [*make, "evidence-dev"],
        env={
            **os.environ,
            "DRIFT_MANIFEST": str(manifest.resolve()),
            "ANSIBLE_REMEDIATION_ENABLED": "true",
            "RETENTION_MIN_AGE_DAYS": "0",
        },
        check=True,
    )
    baseline_runs = collect()
    add_host_baseline(manifest, baseline_runs["ansible"])
    check_report(baseline_runs, [], ansible_managed=True)

    repaired = False
    try:
        set_demo_log_level("debug")
        runs = collect()
        drift = check_report(runs, [_mismatch], ansible_managed=True)
        (run_dir / "drift.json").write_text(json.dumps(drift, indent=2) + "\n")
        result = json.loads(
            subprocess.check_output(
                [
                    *make,
                    "remediate",
                    f"REPORT_ID={drift['id']}",
                    "FINDING_KIND=mismatch",
                ],
                text=True,
            )
        )
        repaired = True
    finally:
        if not repaired:
            set_demo_log_level("info")

    verification = result["post_state"]["collection_run_id"]
    print(
        f"Remediation {result['id']} succeeded. Verification run {verification}.",
        flush=True,
    )
    check_report({**runs, "ansible": verification}, [], ansible_managed=True)
    subprocess.run([*make, "retention-stage", f"RUN_ID={verification}"], check=True)
    subprocess.run([*make, "retention", f"RUN_ID={verification}"], check=True)
    evidence = json.loads(subprocess.check_output([*make, "evidence"], text=True))
    query = f"run_id={evidence['id']}&format=markdown"
    with urlopen(f"{api}/evidence/report?{query}", timeout=10) as response:
        (run_dir / "evidence.md").write_bytes(response.read())
    print(
        f"Evidence run {evidence['id']} was {evidence['status']}. Reports in {run_dir}."
    )
    if evidence["status"] != "ok":
        raise SystemExit(f"Incomplete evidence: {evidence['collectors']}")


if __name__ == "__main__":
    main()
