import json
import sys
from urllib.request import Request, urlopen


def main() -> int:
    exit_code = 0
    for source in ("k8s", "ansible"):
        request = Request(
            f"http://127.0.0.1:8000/api/v1/collect/{source}", method="POST"
        )
        try:
            with urlopen(request, timeout=90) as response:
                run = json.load(response)
        except (OSError, ValueError) as error:
            print(f"{source}: {error}", file=sys.stderr)
            exit_code = 1
            continue

        print(json.dumps(run))
        if run["status"] != "ok":
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
