FROM golang:1.25.11-bookworm@sha256:b96f24a8d7d010ea0acb9c3ba99064740f02b6b984612b28bd3c9c5ab9453e38 AS build
ENV CGO_ENABLED=0
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    go install github.com/minio/minio@RELEASE.2025-10-15T17-29-55Z
RUN install -d -o 10002 -g 10002 /data /var/lib/minio \
    && install -d -m 1777 /tmp

FROM scratch
COPY --from=build /go/bin/minio /minio
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build --chown=10002:10002 /data /data
COPY --from=build --chown=10002:10002 /var/lib/minio /var/lib/minio
COPY --from=build /tmp /tmp
ENV HOME=/var/lib/minio
USER 10002:10002
ENTRYPOINT ["/minio", "server", "/data"]
