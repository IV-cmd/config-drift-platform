output "snapshot_buckets" {
  value = sort(keys(minio_s3_bucket.snapshots))
}
