import json
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import Request, urlopen
from uuid import uuid4

import psycopg
from minio import Minio

POSTGRES_IMAGE = (
    "postgres:17.12-bookworm@sha256:"
    "1eff563f6c868b9b433566e9f3cf6e5c79fbd3b95bf70ec7277d376cdbfc50d7"
)


def vault_secrets() -> dict[str, str]:
    token = Path("/run/secrets/vault-token").read_text().strip()
    request = Request(
        f"{os.environ['VAULT_ADDR']}/v1/secret/data/platform",
        headers={"X-Vault-Token": token},
    )
    with urlopen(request, timeout=10) as response:
        return json.load(response)["data"]["data"]


def test_postgres(password: str) -> None:
    host = f"config-drift-ci-{uuid4().hex[:12]}"
    try:
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-d",
                "--name",
                host,
                "--network",
                os.environ["CI_DOCKER_NETWORK"],
                "-e",
                "POSTGRES_DB=config_drift_test",
                "-e",
                "POSTGRES_PASSWORD",
                POSTGRES_IMAGE,
            ],
            check=True,
            env={**os.environ, "POSTGRES_PASSWORD": password},
            stdout=subprocess.DEVNULL,
        )
        _wait_for_postgres(host, password)
        encoded = quote(password, safe="")
        url = f"postgresql+psycopg://postgres:{encoded}@{host}/config_drift_test"
        subprocess.run(
            ["make", "test", f"PYTHON={sys.executable}"],
            check=True,
            env={**os.environ, "TEST_DATABASE_URL": url},
        )
    finally:
        subprocess.run(
            ["docker", "rm", "-f", host],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )


def _wait_for_postgres(host: str, password: str) -> None:
    for _ in range(30):
        try:
            with psycopg.connect(
                host=host,
                dbname="config_drift_test",
                user="postgres",
                password=password,
                connect_timeout=2,
            ):
                return
        except psycopg.OperationalError:
            time.sleep(1)
    raise RuntimeError("Isolated PostgreSQL failed credential/readiness check")


def live_smoke(secrets: dict[str, str]) -> None:
    storage = Minio(
        "minio:9000",
        secrets["minio_access_key"],
        secrets["minio_secret_key"],
        secure=False,
    )
    storage.list_buckets()
    print("MinIO credential accepted", flush=True)

    with TemporaryDirectory(prefix="jenkins-ssh-") as temp:
        key = Path(temp, "id_ed25519")
        key.touch(mode=0o600)
        key.write_text(secrets["ansible_private_key"])
        known_hosts = Path(temp, "known_hosts")
        for host in ("vm-a", "vm-b"):
            public_key = subprocess.check_output(
                [
                    "docker",
                    "exec",
                    f"config-drift-platform-{host}-1",
                    "cat",
                    "/etc/ssh/ssh_host_ed25519_key.pub",
                ],
                text=True,
            )
            known_hosts.write_text(f"{host} {public_key}")
            subprocess.run(
                [
                    "ssh",
                    "-o",
                    f"UserKnownHostsFile={known_hosts}",
                    "-o",
                    "StrictHostKeyChecking=yes",
                    "-o",
                    "BatchMode=yes",
                    "-o",
                    "ConnectTimeout=5",
                    "-i",
                    str(key),
                    f"collector@{host}",
                    "true",
                ],
                check=True,
            )
        print("SSH credential accepted by both targets", flush=True)

    for source in ("k8s", "ansible"):
        request = Request(
            f"http://control-plane:8000/api/v1/collect/{source}", method="POST"
        )
        with urlopen(request, timeout=90) as response:
            run = json.load(response)
        if run["status"] != "ok":
            raise RuntimeError(f"{source} collection did not complete")
        print(f"{source} collection run {run['id']} completed", flush=True)


def main() -> None:
    if sys.argv[1:] not in (["test"], ["smoke"]):
        raise SystemExit("Usage: jenkins_ci.py test|smoke")
    try:
        secrets = vault_secrets()
    except (OSError, KeyError, ValueError) as error:
        raise SystemExit(f"Vault secret read failed ({type(error).__name__})") from None

    if sys.argv[1] == "test":
        test_postgres(secrets["postgres_password"])
    else:
        live_smoke(secrets)


if __name__ == "__main__":
    main()
