from collections.abc import Iterable, Iterator
from time import perf_counter

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.routing import APIRoute
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Histogram,
    generate_latest,
)
from prometheus_client.core import CounterMetricFamily, GaugeMetricFamily, Metric
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session
from starlette.middleware.base import RequestResponseEndpoint

from app.models.drift import DriftEvaluation
from app.models.evidence import EvidenceRun
from app.models.facts import CollectionRun
from app.models.remediation import Remediation

SOURCES = ("k8s", "ansible")
RUN_STATUSES = ("ok", "partial", "failed")
OUTCOMES = ("success", "partial", "failed")
FINDING_KINDS = ("missing", "mismatch", "unexpected", "unverified")
COLLECTORS = ("vulnerability", "rbac", "network_policy", "certificate", "retention")
COLLECTOR_STATUSES = ("ok", "failed")


class PlatformMetrics:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def collect(self) -> Iterator[Metric]:
        with Session(self.engine) as session:
            yield self._collection_runs(session)
            yield self._drift_findings(session)
            yield self._remediation_runs(session)
            yield self._evidence_runs(session)

    @staticmethod
    def _collection_runs(session: Session) -> Metric:
        metric = CounterMetricFamily(
            "platform_collection_runs",
            "Persisted fact collection runs",
            labels=["source", "status"],
        )
        counts = {
            (source, status): count
            for source, status, count in session.execute(
                select(
                    CollectionRun.source, CollectionRun.status, func.count()
                ).group_by(CollectionRun.source, CollectionRun.status)
            )
        }
        for source in SOURCES:
            for status in RUN_STATUSES:
                metric.add_metric([source, status], counts.get((source, status), 0))
        return metric

    @staticmethod
    def _drift_findings(session: Session) -> Metric:
        metric = GaugeMetricFamily(
            "platform_drift_findings",
            "Findings in the latest drift report",
            labels=["category"],
        )
        counts = session.scalar(
            select(DriftEvaluation.counts).order_by(DriftEvaluation.id.desc()).limit(1)
        )
        if counts is not None:
            for kind in FINDING_KINDS:
                metric.add_metric([kind], counts.get(kind, 0))
        return metric

    @staticmethod
    def _remediation_runs(session: Session) -> Metric:
        metric = CounterMetricFamily(
            "platform_remediations",
            "Persisted terminal remediation attempts",
            labels=["outcome"],
        )
        counts = {
            outcome: count
            for outcome, count in session.execute(
                select(Remediation.status, func.count())
                .where(Remediation.finished_at.is_not(None))
                .group_by(Remediation.status)
            )
        }
        for outcome in OUTCOMES:
            metric.add_metric([outcome], counts.get(outcome, 0))
        return metric

    @staticmethod
    def _evidence_runs(session: Session) -> Metric:
        metric = CounterMetricFamily(
            "platform_evidence_collector_runs",
            "Persisted evidence collector runs",
            labels=["collector", "status"],
        )
        labels = [
            (collector, status)
            for collector in COLLECTORS
            for status in COLLECTOR_STATUSES
        ]
        counts = session.execute(
            select(
                *[
                    func.count().filter(
                        EvidenceRun.collector_results[collector]["status"].as_string()
                        == status
                    )
                    for collector, status in labels
                ]
            )
        ).one()
        for (collector, status), count in zip(labels, counts, strict=True):
            metric.add_metric([collector, status], count)
        return metric


def install_metrics(app: FastAPI, routers: Iterable[APIRouter]) -> None:
    registry = CollectorRegistry()
    latency = Histogram(
        "platform_http_request_duration_seconds",
        "API request execution time through response headers",
        ["method", "route", "status_class"],
        buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 15, 60),
        registry=registry,
    )
    for router in routers:
        for route in router.routes:
            if (
                isinstance(route, APIRoute)
                and route.path.startswith("/api/v1/")
                and "GET" in (route.methods or ())
            ):
                latency.labels("GET", route.path, "2xx")
                latency.labels("GET", route.path, "5xx")

    @app.middleware("http")
    async def observe(request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = perf_counter()
        code = 500
        try:
            response = await call_next(request)
            code = response.status_code
            return response
        finally:
            path = getattr(request.scope.get("route"), "path", "")
            if path.startswith("/api/v1/") and request.method in ("GET", "POST"):
                latency.labels(request.method, path, f"{code // 100}xx").observe(
                    perf_counter() - start
                )

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request) -> Response:
        platform = CollectorRegistry()
        platform.register(PlatformMetrics(request.app.state.engine))
        return Response(
            generate_latest(platform) + generate_latest(registry),
            media_type=CONTENT_TYPE_LATEST,
        )
