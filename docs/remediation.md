# Ansible remediation

M3 lets an operator select one saved drift finding and reconcile a VM setting.
The Compose demo manages `config.log_level` on `host/vm-a` through
`/home/collector/demo-log-level.conf`. The Ansible play writes that file as
the unprivileged `collector` user.

## Run the demo

Use the [collection setup](setup.md) and Python 3.12. Start the stack with
the mutation endpoint enabled and the M3 demo manifest mounted.

```sh
ANSIBLE_REMEDIATION_ENABLED=true DRIFT_MANIFEST=./remediation-demo.yml make collect-dev
docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml -f deploy/collect.compose.yml \
  exec -T --user collector vm-a sh -c \
  'printf "%s\n" debug > /home/collector/demo-log-level.conf'
make collect
report=$(make drift)
printf '%s\n' "$report"
report_id=$(printf '%s' "$report" | python3.12 -c 'import json, sys; print(json.load(sys.stdin)["id"])')
make remediate REPORT_ID="$report_id"
curl -fsS "http://127.0.0.1:8000/api/v1/drift/reports/$report_id/remediations"
make drift
```

The first report should show expected `info` and observed `debug`. The
remediation record should show `debug` in `pre_state` and `info` in
`post_state`, with distinct collection run IDs. The next drift report
should have zero mismatches for `config.log_level`. M2 reports other facts
on a managed subject as `unexpected` under this single-key manifest. For a
report with zero findings, include the other reviewed facts for `host/vm-a`
in the manifest.

To demonstrate a missing setting, remove the file from `vm-a`, collect and
evaluate again, then use the new report ID with
`make remediate REPORT_ID="$report_id" FINDING_KIND=missing`.

`make collect-dev` with the default environment disables remediation and
switches back to the kind manifest.

## API and audit history

`POST /api/v1/drift/reports/{id}/remediate` takes one finding selector.

```json
{"kind":"mismatch","source":"ansible","subject":"host/vm-a","key":"config.log_level"}
```

Only a saved `missing` or `mismatch` finding for the supported key and host
is eligible. The current manifest must manage the same desired value.
There is one active attempt per host. A fresh preflight read checks that the
saved finding still describes the host before the play runs. Both reads
collect the whole inventory and verify against the exact returned
collection run. Only the fixed write play is limited to `vm-a`.

HTTP `201` returns the attempt record. Use its status to determine the outcome.
`make remediate` exits successfully only on `success`. An ineligible or
stale request returns `409`, a missing report returns `404`, and disabled
remediation returns `503`. An attempt that reaches preflight is recorded
even if the service declines to write.

| Status | Meaning |
| --- | --- |
| `running` | The host is reserved. An attempt interrupted by a service or database failure can remain in this state and requires manual reconciliation. |
| `success` | Ansible completed and fresh collection verified the desired value. |
| `failed` | Preflight rejected a stale finding, or Ansible failed and verified drift remains. |
| `partial` | A fresh read could not verify the host, or the Ansible result and fresh evidence disagreed. |

`GET /api/v1/drift/reports/{id}/remediations` returns attempts newest first.
Each attempt stores the selected finding, action, timestamps, and the
available pre- and post-action observations. An observation records the run
ID, run status, whether the host was verified, and whether the fact was
present. An absent file on a verified host is distinct from an unverified
host. Enable the mutation endpoint only in the trusted local Compose demo.

## Live verification

In the local Compose lab, report 21 found `debug` on `vm-a`. Remediation 1
recorded `debug` from run 46 and `info` from run 47. With the other observed
`vm-a` facts included in the test manifest, report 22 used run 47 and had
zero findings. Both hosts appeared in run 47, and the file on `vm-b` was
unchanged. Remediation 3 also restored a deleted file. Requests for stale,
unexpected, unverified, and unmanaged findings were rejected.

For the larger pattern, see the manual remediation branch in
[AWS Config and Systems Manager Automation](https://aws.amazon.com/blogs/mt/remediate-noncompliant-aws-config-rules-with-aws-systems-manager-automation-runbooks/).
