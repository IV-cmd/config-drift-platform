import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def main() -> None:
    report_id = os.environ.get("REPORT_ID", "")
    kind = os.environ.get("FINDING_KIND", "mismatch")
    if not report_id.isascii() or not report_id.isdecimal() or int(report_id) < 1:
        raise SystemExit("Set REPORT_ID to a positive drift report ID")
    if kind not in {"mismatch", "missing"}:
        raise SystemExit("FINDING_KIND must be mismatch or missing")
    url = f"http://127.0.0.1:8000/api/v1/drift/reports/{report_id}/remediate"
    finding = {
        "kind": kind,
        "source": "ansible",
        "subject": "host/vm-a",
        "key": "config.log_level",
    }
    request = Request(
        url,
        data=json.dumps(finding).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=210) as response:
            result = json.load(response)
    except HTTPError as error:
        raise SystemExit(f"HTTP {error.code} {error.read().decode()}") from error
    except (URLError, TimeoutError) as error:
        raise SystemExit(str(error)) from error
    print(json.dumps(result))
    if result["status"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
