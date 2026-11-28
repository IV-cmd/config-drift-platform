import json
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

_trivy = (
    "aquasec/trivy:0.69.3"
    "@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c"
)


def image_config_digest(archive: str) -> str:
    with tarfile.open(archive) as image:
        manifest = image.extractfile("manifest.json")
        if manifest is None:
            raise ValueError("Docker archive manifest was missing")
        entries = json.load(manifest)
        if len(entries) != 1:
            raise ValueError("Expected one image in the Docker archive")
        config = image.extractfile(entries[0]["Config"])
        if config is None:
            raise ValueError("Docker archive image config was missing")
        return f"sha256:{sha256(config.read()).hexdigest()}"


def scan(container: str) -> dict[str, Any]:
    try:
        image = subprocess.check_output(
            [
                "docker",
                "container",
                "inspect",
                "--format",
                "{{.Image}}",
                container,
            ],
            text=True,
            timeout=15,
        ).strip()
        with TemporaryDirectory() as directory:
            archive = str(Path(directory) / "image.tar")
            subprocess.run(
                ["docker", "image", "save", "-o", archive, image],
                check=True,
                timeout=60,
            )
            config_digest = image_config_digest(archive)
            output = subprocess.check_output(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--mount",
                    f"type=bind,src={archive},dst=/image.tar,readonly",
                    "--mount",
                    "type=volume,src=config-drift-trivy-cache,dst=/root/.cache/trivy",
                    _trivy,
                    "image",
                    "--input",
                    "/image.tar",
                    "--scanners",
                    "vuln",
                    "--format",
                    "json",
                    "--timeout",
                    "3m",
                    "--quiet",
                ],
                timeout=240,
            )
            return {
                "image_id": image,
                "config_digest": config_digest,
                "scanned_at": datetime.now(UTC).isoformat(),
                "scan": json.loads(output),
            }
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        tarfile.TarError,
    ):
        return {}


if __name__ == "__main__":
    started_at = datetime.now(UTC).isoformat()
    print(json.dumps({"started_at": started_at, **scan(sys.argv[1])}))
