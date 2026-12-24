import os
from uuid import uuid4
import asyncio
import time

import httpx
from fastapi import FastAPI, HTTPException, Header, Request
from pydantic import BaseModel
from services.common.observability import setup_observability
from prometheus_client import Counter, Gauge

RISK_TIMEOUT = httpx.Timeout(timeout = 1.5, connect = 0.5)

EXECUTION_TIMEOUT = httpx.Timeout(timeout = 1.5, connect = 0.5)

MAX_ATTEMPTS = 2 # Initial attempt + 1 retry
RETRY_BACKOFF_SECONDS = 0.2

RETRYABLE_STATUS_CODES = {
        502,
        503,
        504,
        }

DEPENDENCY_RETRIES = Counter(
        "dependency_retries_total",
        "Number of dependency retry attempts",
        ["service", "reason"],
        )

DEPENDENCY_TIMEOUTS = Counter(
        "dependency_timeouts_total",
        "Number of dependency timeouts",
        ["service"],
        )

CIRCUIT_FAILURE_THRESHOLD = 3
CIRCUIT_RECOVERY_SECONDS = 10

CIRCUIT_REJECTIONS = Counter(
        "circuit_breaker_rejections_total",
        "Requests rejected because a dependency circuit is open",
        ["service"],
        )

CIRCUIT_STATE = Gauge(
        "circuit_breaker_state",
        "Circuit breaker state: 0=closed, 1=half, 2=open",
        ["service"],
        )

order_results = {}
order_locks = {}

app = FastAPI(title = "Order Service")

setup_observability(app, "order-service")

RISK_SERVICE_URL = os.getenv("RISK_SERVICE_URL", "http://localhost:8001",)

EXECUTION_SERVICE_URL = os.getenv("EXECUTION_SERVICE_URL", "http://localhost:8002",)

class Order(BaseModel):
    symbol: str
    side: str
    quantity: int
    price: float

@app.get("/health")
def health():
    return {"status": "healthy"}

class CircuitBreaker:
    def __init__(
            self,
            service_name: str,
            failure_threshold: int = CIRCUIT_FAILURE_THRESHOLD,
            recovery_seconds: int = CIRCUIT_RECOVERY_SECONDS,
            ):
        self.service_name = service_name
        self.failure_threshold = failure_threshold
        self.recovery_seconds = recovery_seconds

        self.failure_count = 0
        self.state = "closed"
        self.opened_at = None

        CIRCUIT_STATE.labels(service = self.service_name).set(0)

    def before_request(self):
        if self.state != "open":
            return

        elapsed = time.monotonic() - self.opened_at

        if elapsed >= self.recovery_seconds:
            self.state = "half_open"

            CIRCUIT_STATE.labels(service = self.service_name).set(1)

            return

        CIRCUIT_REJECTIONS.labels(service = self.service_name).inc()

        raise HTTPException(
                status_code = 503,
                detail = f"{self.service_name} circuit breaker is open",
                )

    def record_success(self):
        self.failure_count = 0
        self.state = "closed"
        self.opened_at = None

        CIRCUIT_STATE.labels(service = self.service_name).set(0)

    def record_failure(self):
        if self.state == "half_open":
            self._open()
            return

        self.failure_count += 1

        if self.failure_count >= self.failure_threshold:
            self._open()

    def _open(self):
        self.state = "open"
        self.opened_at = time.monotonic()

        CIRCUIT_STATE.labels(service = self.service_name).set(2)

CIRCUIT_BREAKERS = {
        "risk-service": CircuitBreaker("risk-service"),
        "execution-service": CircuitBreaker("execution-service"),
        }

async def post_with_retry(client: httpx.AsyncClient, url: str, *, payload:dict, headers: dict, timeout: httpx.Timeout, service_name: str):
    breaker = CIRCUIT_BREAKERS[service_name]
    breaker.before_request()

    for attempt in range(1, MAX_ATTEMPTS + 1):

        try:
            response = await client.post(url, json = payload, headers = headers, timeout = timeout)

            if response.status_code in RETRYABLE_STATUS_CODES:
                if attempt < MAX_ATTEMPTS:
                    DEPENDENCY_RETRIES.labels(
                            service = service_name,
                            reason = str(response.status_code),
                            ).inc()

                    await asyncio.sleep(RETRY_BACKOFF_SECONDS * attempt)

                    continue

                breaker.record_failure()

                raise HTTPException(
                        status_code = 503,
                        detail = (
                            f"{service_name} returned "
                            f"{response.status_code} after retries"
                            ),
                        )

            response.raise_for_status()

            breaker.record_success()

            return response

        except httpx.TimeoutException:
            DEPENDENCY_TIMEOUTS.labels(service = service_name).inc()

            if attempt == MAX_ATTEMPTS:
                breaker.record_failure()

                raise HTTPException(
                        status_code = 504,
                        detail = f"{service_name} timed out after retries",
                        )

            DEPENDENCY_RETRIES.labels(
                    service = service_name,
                    reason = "timeout",
                    ).inc()

        except httpx.RequestError:
            if attempt == MAX_ATTEMPTS:
                breaker.record_failure()

                raise HTTPException(
                        status_code = 503,
                        detail = f"{service_name} is unreachable after retries",
                        )

            DEPENDENCY_RETRIES.labels(
                    service = service_name,
                    reason = "request_error",
                    ).inc()

        await asyncio.sleep(
                RETRY_BACKOFF_SECONDS * attempt
                )
@app.post("/orders")
async def submit_order(
    order: Order,
    request: Request,
    x_idempotency_key: str = Header(..., alias="X-Idempotency-Key"),
):
    payload = order.model_dump()

    key_lock = order_locks.setdefault(
        x_idempotency_key,
        asyncio.Lock(),
    )

    async with key_lock:
        cached = order_results.get(x_idempotency_key)

        if cached is not None:
            if cached["payload"] != payload:
                raise HTTPException(
                    status_code=409,
                    detail="Idempotency key already used with a different order",
                )

            return {
                **cached["result"],
                "idempotent_replay": True,
            }

        request_id = request.state.request_id

        async with httpx.AsyncClient() as client:
            try:
                risk_response = await post_with_retry(
                    client,
                    f"{RISK_SERVICE_URL}/risk/check",
                    payload = payload,
                    headers={"X-Request-ID": request_id},
                    timeout=RISK_TIMEOUT,
                    service_name = "risk-service",
                )
                risk_response.raise_for_status()

            except httpx.TimeoutException:
                raise HTTPException(
                    status_code=504,
                    detail="risk-service timed out",
                )

            risk_result = risk_response.json()

            if not risk_result["approved"]:
                result = {
                    "order_id": None,
                    "request_id": request_id,
                    "status": "REJECTED",
                    "reason": risk_result["reason"],
                }

                order_results[x_idempotency_key] = {
                        "payload": payload,
                        "result": result,
                        }

                return {
                        **result,
                        "idempotency_replay": False,
                        }

            try:
                execution_response = await post_with_retry(
                    client,
                    f"{EXECUTION_SERVICE_URL}/execute",
                    payload = payload,
                    headers={
                        "X-Request-ID": request_id,
                        "X-Idempotency-Key": x_idempotency_key,
                    },
                    timeout=EXECUTION_TIMEOUT,
                    service_name = "execution-service",
                )
                execution_response.raise_for_status()

            except httpx.TimeoutException:
                raise HTTPException(
                    status_code=504,
                    detail="execution-service timed out",
                )

            execution_result = execution_response.json()

        order_id = str(uuid4())

        result = {
            "order_id": order_id,
            "request_id": request_id,
            "status": execution_result["status"],
            "symbol": execution_result["symbol"],
            "quantity": execution_result["quantity"],
            "execution_price": execution_result["execution_price"],
        }

        order_results[x_idempotency_key] = {
            "payload": payload,
            "result": result,
        }

        return {
            **result,
            "idempotent_replay": False,
        }

