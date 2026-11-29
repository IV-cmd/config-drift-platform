# Platform reliability objectives

Run `make observability` after the first `make collect` has applied migrations.
Open [Grafana](http://127.0.0.1:3000/d/config-drift-platform) and
[Prometheus targets](http://127.0.0.1:9090/targets). Prometheus scrapes
`/metrics` every ten seconds. Compose provisions the data source and dashboard.

## Objectives

| Objective | Indicator | Window |
|---|---|---|
| At least 99% of fact collections succeed | Completed `ok` runs divided by all completed Kubernetes and Ansible runs. Both `partial` and `failed` runs count in the denominator. | Rolling 7 days |
| At least 99% of eligible API reads return successfully within 500 ms | `2xx` API GETs lasting at most 500 ms divided by all `2xx` and `5xx` API GETs. | Rolling 7 days |

The API indicator includes route and database work through response headers.
Health probes, scrapes, writes, and `4xx` responses are outside the indicator.
The count panel includes failures and the fixed histogram bucket counts only
successful reads within the threshold. The separate p99 panel estimates the
99th percentile among successful reads over five minutes.

PromQL terms for the collection indicator:

```promql
sum(increase(platform_collection_runs_total{status="ok"}[7d]))
sum(increase(platform_collection_runs_total[7d]))
```

PromQL terms for the API indicator:

```promql
sum(increase(platform_http_request_duration_seconds_bucket{
  method="GET", status_class="2xx", le="0.5"
}[7d]))
sum(increase(platform_http_request_duration_seconds_count{
  method="GET", status_class=~"2xx|5xx"
}[7d]))
```

The dashboard displays a ratio only when the denominator is positive.
`increase()` estimates changes between scrapes and handles counter resets.
A new Prometheus instance needs a baseline scrape before it can observe
counter movement. A short lab run demonstrates signal movement over the
observed part of the window.

## Metric sources

| Metric | Source |
|---|---|
| `platform_collection_runs_total{source,status}` | All persisted fact collection runs, including remediation reads. |
| `platform_drift_findings{category}` | Counts from the latest stored drift report. |
| `platform_remediations_total{outcome}` | Terminal remediation attempts. |
| `platform_evidence_collector_runs_total{collector,status}` | Collector execution status saved in each evidence run. A completed scan with a compliance failure increments `ok`. |
| `platform_http_request_duration_seconds{method,route,status_class}` | In-process API histogram. The route label uses the registered template, so report IDs reuse the same series. |

The database backs the four platform metrics so they include CLI-created
records and survive API restarts. The local lab scrapes one API instance.
The histogram restarts with that process. A database error returns HTTP 503
on the scrape, which Prometheus records as target `up=0`.

## Reproduce the lab checks

Start the evidence lab and observability stack. Wait for the first healthy
scrape before generating traffic or fact runs. Use the same Compose project
when stopping and restarting a target.

```sh
make collect
make drift
curl -fsS http://127.0.0.1:8000/api/v1/drift/reports >/dev/null
docker stop config-drift-platform-vm-b-1
make collect                    # exits nonzero after saving a partial Ansible run
docker start config-drift-platform-vm-b-1
make collect
make evidence
```

Give Prometheus a scrape between the failure and recovery. Check the Ansible
`partial` series increased, then both `ok` series after recovery. The collection
SLI should move on both steps. The successful read contributes to the API
histogram and will appear in the rolling ratio after a scrape. Compare raw
series at [the metrics endpoint](http://127.0.0.1:8000/metrics).

[Prometheus histogram practices](https://prometheus.io/docs/practices/histograms/)
