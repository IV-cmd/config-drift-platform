# Interview writeup

## Project in 30 seconds

> I built a FastAPI control plane that collects Kubernetes and VM facts,
> compares them with a declared baseline, and lets an operator repair one
> supported Ansible finding. It re-collects facts to verify the repair and
> stores the result in Postgres. An audit report links the original drift
> finding, remediation attempt, and verified state to the other evidence
> collected in that run.

## Why track run status and item verdicts separately?

> They answer two different questions. Run status tells me whether the
> collectors completed. Item verdicts tell me what they found. I want an
> auditor to distinguish a completed scan that found a bad state from
> an unavailable scanner that left a gap in coverage.

In the live demo, all five collectors completed. The evidence run was
`ok` and the Trivy item was `fail` because the scan found three critical
vulnerabilities against a limit of zero. In the isolation test, Trivy
was unavailable. The run was `partial`, the vulnerability item was
`unknown`, and the RBAC failure still appeared. That makes it possible
to monitor collection failures while keeping the actual findings visible.
[Live evidence](samples/evidence.md#collector-results) ·
[Isolation test](../control-plane/tests/test_evidence_report.py)

## Why re-check before running Ansible?

> A drift report is a historical observation. Someone could have already
> fixed the setting, or the desired value could have changed. Before
> writing, I require a saved, supported finding, confirm the current
> manifest still expects the same value, and read the host again. I
> record success only after the play succeeds and a fresh read verifies
> the desired state.

The stale-finding test starts with observed `debug` and desired `info`.
The fresh read already sees `info`, so the request is rejected and the
write never runs. One active attempt per host prevents overlapping writes
through the platform. Manual changes can still race with the write
between the preflight read and the Ansible play. The write targets only
`vm-a`. Verification reads the full inventory and records partial
coverage if a host is unreachable.
[Stale-finding test](../control-plane/tests/test_remediation.py#L95-L115) ·
[Live remediation](remediation.md#live-verification)

## Why use append-only snapshots for audit evidence?

> I need to answer what the platform observed at the time. Each collection
> gets its own ID and timestamps. Each drift report saves the snapshot IDs
> it used and the findings it produced. Remediation links the triggering
> report to its preflight and verification runs. A later clean collection
> leaves the original mismatch available for inspection.

In the live demo, drift report `2` captured `debug` and pointed to Ansible
run `4`. Remediation `1` recorded verification run `6`, and report `3`
used run `6` for its clean result. Evidence run `1` saved references to both
reports and the remediation attempt. The evidence report remains readable by
run ID after newer runs. This history uses more storage with each run and
relies on database access controls. Independently recomputing a drift report
would also require the original desired-state manifest and comparator version.
[Drift report 2](samples/drift.json) · [Evidence run 1](samples/evidence.md) ·
[History regression](../control-plane/tests/test_evidence_report.py)

For more failure cases, see the [learning log](../LEARNING_LOG.md).
