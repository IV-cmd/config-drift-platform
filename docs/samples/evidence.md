# Compliance evidence run 1

Collected from 2026-11-29T05:12:48.512325+00:00 to 2026-11-29T05:12:50.789755+00:00.
Collection status **ok**.
NetworkPolicy entries record configuration coverage by traffic direction.
Traffic tests are needed to establish whether traffic is actually blocked.

## Collector results

- **rbac** · ok
- **retention** · ok
- **certificate** · ok
- **vulnerability** · ok
- **network_policy** · ok

## Findings by category

- **certificate** · 1 pass, 0 fail, 1 warn, 0 unknown
- **drift** · 1 pass, 1 fail, 0 warn, 0 unknown
- **network_policy** · 0 pass, 0 fail, 18 warn, 1 unknown
- **rbac** · 0 pass, 12 fail, 0 warn, 0 unknown
- **remediation** · 1 pass, 0 fail, 0 warn, 0 unknown
- **retention** · 1 pass, 0 fail, 0 warn, 0 unknown
- **vulnerability** · 0 pass, 1 fail, 0 warn, 0 unknown

## Evidence items

### certificate · warn

secret/evidence-demo/demo-tls · 2026-11-29T05:12:50.779082+00:00

    {
      "expires_at": "2026-12-19T05:12:25+00:00",
      "days_remaining": 19.9997,
      "sha256_fingerprints": [
        "c737840211cb5e38d1abb18048ddaaa8acaab19101e0264ae17e5eff9f3fda4d"
      ]
    }

### certificate · pass

platform/kubernetes-ca · 2026-11-29T05:12:50.779082+00:00

    {
      "expires_at": "2036-11-26T05:11:51+00:00",
      "days_remaining": 3649.9993,
      "sha256_fingerprints": [
        "f874dd36e297b494bc3993bc2b0ca58aa19e7fc1cdd861570db18e365e2ced79"
      ]
    }

### drift · fail

drift-report/2 · 2026-11-29T05:12:50.789755+00:00

[Drift report 2](http://127.0.0.1:8000/api/v1/drift/reports/2)

    {
      "counts": {
        "missing": 0,
        "mismatch": 1,
        "unexpected": 0,
        "unverified": 0
      },
      "report_id": 2,
      "evaluated_at": "2026-11-29T05:12:35.371737+00:00"
    }

### drift · pass

drift-report/3 · 2026-11-29T05:12:50.789755+00:00

[Drift report 3](http://127.0.0.1:8000/api/v1/drift/reports/3)

    {
      "counts": {
        "missing": 0,
        "mismatch": 0,
        "unexpected": 0,
        "unverified": 0
      },
      "report_id": 3,
      "evaluated_at": "2026-11-29T05:12:43.942531+00:00"
    }

### network_policy · warn

namespace/default · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "No standard NetworkPolicy objects"
    }

### network_policy · warn

namespace/kube-node-lease · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "No standard NetworkPolicy objects"
    }

### network_policy · warn

namespace/kube-public · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "No standard NetworkPolicy objects"
    }

### network_policy · warn

namespace/kube-system · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "No standard NetworkPolicy objects"
    }

### network_policy · warn

namespace/local-path-storage · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "No standard NetworkPolicy objects"
    }

### network_policy · warn

pod/default/drift-demo-97bb6f96c-2tkpn · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/default/drift-demo-97bb6f96c-tw7qd · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/evidence-demo/selected · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": [
        "demo-ingress"
      ]
    }

### network_policy · warn

pod/evidence-demo/uncovered · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/coredns-589f44dc88-4nvg7 · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/coredns-589f44dc88-qbgkn · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/etcd-config-drift-fresh-control-plane · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/kindnet-z7689 · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/kube-apiserver-config-drift-fresh-control-plane · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/kube-controller-manager-config-drift-fresh-control-plane · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/kube-proxy-pk94q · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/kube-system/kube-scheduler-config-drift-fresh-control-plane · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · warn

pod/local-path-storage/local-path-provisioner-56c4685b7c-fvsrd · 2026-11-29T05:12:50.771830+00:00

    {
      "egress_policy_names": [],
      "ingress_policy_names": []
    }

### network_policy · unknown

cilium.io · 2026-11-29T05:12:50.771830+00:00

    {
      "reason": "Cilium API group was absent"
    }

### rbac · fail

cluster/kubeadm:apiserver-kubelet-client · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "*"
        ],
        "apiGroups": [
          ""
        ],
        "resources": [
          "nodes/log",
          "nodes/metrics",
          "nodes/proxy",
          "nodes/stats"
        ]
      },
      "subject": {
        "kind": "User",
        "name": "kube-apiserver-kubelet-client",
        "apiGroup": "rbac.authorization.k8s.io"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:kubelet-api-admin",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/kubeadm:apiserver-kubelet-client · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "*"
        ],
        "apiGroups": [
          ""
        ],
        "resources": [
          "nodes/configz",
          "nodes/healthz",
          "nodes/pods"
        ]
      },
      "subject": {
        "kind": "User",
        "name": "kube-apiserver-kubelet-client",
        "apiGroup": "rbac.authorization.k8s.io"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:kubelet-api-admin",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/kubeadm:cluster-admins · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "*"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "Group",
        "name": "kubeadm:cluster-admins",
        "apiGroup": "rbac.authorization.k8s.io"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "cluster-admin",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/kubeadm:cluster-admins · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "*"
        ],
        "nonResourceURLs": [
          "*"
        ]
      },
      "subject": {
        "kind": "Group",
        "name": "kubeadm:cluster-admins",
        "apiGroup": "rbac.authorization.k8s.io"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "cluster-admin",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:disruption-controller · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "get"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*/scale"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "disruption-controller",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:disruption-controller",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:generic-garbage-collector · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "delete",
          "get",
          "list",
          "patch",
          "update",
          "watch"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "generic-garbage-collector",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:generic-garbage-collector",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:horizontal-pod-autoscaler · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "get",
          "update"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*/scale"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "horizontal-pod-autoscaler",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:horizontal-pod-autoscaler",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:horizontal-pod-autoscaler · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "get",
          "list",
          "watch"
        ],
        "apiGroups": [
          "custom.metrics.k8s.io"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "horizontal-pod-autoscaler",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:horizontal-pod-autoscaler",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:horizontal-pod-autoscaler · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "get",
          "list",
          "watch"
        ],
        "apiGroups": [
          "external.metrics.k8s.io"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "horizontal-pod-autoscaler",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:horizontal-pod-autoscaler",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:namespace-controller · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "delete",
          "deletecollection",
          "get",
          "list",
          "watch"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "namespace-controller",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:namespace-controller",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:controller:resourcequota-controller · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "list",
          "watch"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "ServiceAccount",
        "name": "resourcequota-controller",
        "namespace": "kube-system"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:controller:resourcequota-controller",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### rbac · fail

cluster/system:kube-controller-manager · 2026-11-29T05:12:50.747403+00:00

    {
      "rule": {
        "verbs": [
          "list",
          "watch"
        ],
        "apiGroups": [
          "*"
        ],
        "resources": [
          "*"
        ]
      },
      "subject": {
        "kind": "User",
        "name": "system:kube-controller-manager",
        "apiGroup": "rbac.authorization.k8s.io"
      },
      "role_ref": {
        "kind": "ClusterRole",
        "name": "system:kube-controller-manager",
        "apiGroup": "rbac.authorization.k8s.io"
      }
    }

### remediation · pass

remediation/1 · 2026-11-29T05:12:50.789755+00:00

[Drift report 2](http://127.0.0.1:8000/api/v1/drift/reports/2)
[Remediation history](http://127.0.0.1:8000/api/v1/drift/reports/2/remediations)

    {
      "status": "success",
      "subject": "host/vm-a",
      "report_id": 2,
      "finished_at": "2026-11-29T05:12:43.076702+00:00",
      "verified_at": "2026-11-29T05:12:43.070583+00:00",
      "action_taken": "Set the demo log level via Ansible on vm-a",
      "remediation_id": 1,
      "post_collection_run_id": 6
    }

### retention · pass

snapshots-hot/runs/6.json · 2026-11-29T05:12:50.789622+00:00

    {
      "bytes": 1370,
      "phase": "migrated",
      "sha256": "f9c18d6fbef4cca1f5162bf671a8f55935bf06d9204a269dd0e45575cbc1c546",
      "hot_key": "snapshots-hot/runs/6.json",
      "cold_key": "snapshots-cold/runs/6.json",
      "migrated_at": "2026-11-29T05:12:47.455678+00:00",
      "verified_at": "2026-11-29T05:12:47.453329+00:00"
    }

### vulnerability · fail

sha256:f8044f7e905e85a5dbf2c5f87f99948a8bfcd18ece7a0a0912ccaaa9f252a94f · 2026-11-29T05:12:50.705006+00:00

    {
      "targets": [
        "/image.tar (debian 12.15)",
        "Python"
      ],
      "scanned_at": "2026-11-29T05:12:50.610034+00:00",
      "critical_limit": 0,
      "severity_counts": {
        "LOW": 132,
        "HIGH": 105,
        "MEDIUM": 163,
        "UNKNOWN": 18,
        "CRITICAL": 3
      },
      "image_config_digest": "sha256:08195120277722a0f26a2af5ab4ef8320e438fe44675cf5f3bb5a197f452c388"
    }
