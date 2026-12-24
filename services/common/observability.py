import json
import logging
import time
import uuid

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)


REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["service", "method", "path", "status"],
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["service", "method", "path"],
)


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger("agentic-ops")


def setup_observability(app: FastAPI, service_name: str):

    @app.middleware("http")
    async def observability_middleware(request: Request, call_next):
        request_id = request.headers.get(
            "X-Request-ID",
            str(uuid.uuid4()),
        )

        request.state.request_id = request_id

        start = time.perf_counter()

        try:
            response = await call_next(request)
            status = response.status_code

        except Exception:
            status = 500
            raise

        finally:
            duration = time.perf_counter() - start

            REQUEST_COUNT.labels(
                service=service_name,
                method=request.method,
                path=request.url.path,
                status=str(status),
            ).inc()

            REQUEST_LATENCY.labels(
                service=service_name,
                method=request.method,
                path=request.url.path,
            ).observe(duration)

            logger.info(
                json.dumps(
                    {
                        "service": service_name,
                        "request_id": request_id,
                        "method": request.method,
                        "path": request.url.path,
                        "status": status,
                        "latency_ms": round(duration * 1000, 2),
                    }
                )
            )

        response.headers["X-Request-ID"] = request_id

        return response

    @app.get("/metrics")
    def metrics():
        return Response(
            generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )
