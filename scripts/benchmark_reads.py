"""Measure a fixed mix of read-only requests against the local Compose API."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.client import HTTPConnection
from math import ceil
from statistics import median
from time import perf_counter

type Sample = tuple[str, int, float, int]

REQUESTS_PER_ROUTE = 240
TRIALS = 3
WORKER_COUNTS = (1, 8)


def read_mix(paths: dict[str, str], rounds: int) -> list[Sample]:
    connection = HTTPConnection("127.0.0.1", 8000, timeout=10)
    samples = []
    try:
        for _ in range(rounds):
            for name, path in paths.items():
                start = perf_counter()
                connection.request("GET", path)
                response = connection.getresponse()
                size = len(response.read())
                samples.append((name, response.status, perf_counter() - start, size))
    finally:
        connection.close()
    return samples


def trial(paths: dict[str, str], workers: int, requests_per_route: int) -> dict:
    rounds = requests_per_route // workers
    start = perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        batches = [pool.submit(read_mix, paths, rounds) for _ in range(workers)]
        samples = [sample for batch in batches for sample in batch.result()]
    elapsed = perf_counter() - start

    statuses = Counter(status for _, status, _, _ in samples)
    latencies: dict[str, list[float]] = defaultdict(list)
    sizes: dict[str, set[int]] = defaultdict(set)
    for name, status, seconds, size in samples:
        if status == 200:
            latencies[name].append(seconds * 1000)
            sizes[name].add(size)
    return {
        "requests": len(samples),
        "elapsed_seconds": round(elapsed, 6),
        "requests_per_second": round(len(samples) / elapsed, 2),
        "http_statuses": dict(sorted(statuses.items())),
        "routes": {
            name: {
                "p50_ms": percentile(values, 0.50),
                "p95_ms": percentile(values, 0.95),
                "p99_ms": percentile(values, 0.99),
                "response_bytes": sorted(sizes[name]),
            }
            for name, values in latencies.items()
        },
    }


def percentile(values: list[float], quantile: float) -> float:
    return round(sorted(values)[ceil(quantile * len(values)) - 1], 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection-run", type=int, required=True)
    parser.add_argument("--drift-report", type=int, required=True)
    parser.add_argument("--evidence-run", type=int, required=True)
    args = parser.parse_args()
    paths = {
        "facts": (
            f"/api/v1/facts?source=ansible&collection_run_id={args.collection_run}"
        ),
        "drift": f"/api/v1/drift/reports/{args.drift_report}",
        "evidence": f"/api/v1/evidence/runs/{args.evidence_run}",
    }
    started = datetime.now(UTC)
    warmup = trial(paths, workers=1, requests_per_route=30)
    if warmup["http_statuses"] != {200: warmup["requests"]} or warmup["routes"][
        "facts"
    ]["response_bytes"] == [2]:
        raise SystemExit("Use existing run IDs and a complete Ansible snapshot.")

    results = {workers: [] for workers in WORKER_COUNTS}
    for _ in range(TRIALS):
        for workers in WORKER_COUNTS:
            results[workers].append(trial(paths, workers, REQUESTS_PER_ROUTE))

    report = {
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "paths": paths,
        "requests_per_route_per_trial": REQUESTS_PER_ROUTE,
        "results": {
            workers: {
                "median_requests_per_second": median(
                    run["requests_per_second"] for run in runs
                ),
                "trials": runs,
            }
            for workers, runs in results.items()
        },
    }
    print(json.dumps(report, indent=2))
    if any(
        run["http_statuses"] != {200: run["requests"]}
        for runs in results.values()
        for run in runs
    ):
        raise SystemExit("A measured request returned a non-200 response.")


if __name__ == "__main__":
    main()
