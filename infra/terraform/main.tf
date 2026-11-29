provider "minio" {
  minio_server = "127.0.0.1:9000"
}

provider "kubernetes" {
  config_path    = pathexpand("~/.kube/config")
  config_context = "kind-config-drift"
}

locals {
  evidence_rbac = [for doc in split("\n---\n", file("${path.module}/../../deploy/kind/evidence-rbac.yml")) : yamldecode(doc)]
}

resource "minio_s3_bucket" "snapshots" {
  for_each = toset(["snapshots-hot", "snapshots-cold"])
  bucket   = each.key

  lifecycle {
    prevent_destroy = true
  }
}

resource "kubernetes_manifest" "evidence_namespace" {
  manifest = local.evidence_rbac[0]
}

resource "kubernetes_manifest" "evidence_access" {
  for_each = {
    for manifest in slice(local.evidence_rbac, 1, length(local.evidence_rbac)) :
    "${manifest.kind}/${manifest.metadata.name}" => manifest
  }
  manifest   = each.value
  depends_on = [kubernetes_manifest.evidence_namespace]
}
