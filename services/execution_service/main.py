import time

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from services.common.observability import setup_observability
from threading import Lock

app = FastAPI(title="Execution Service")
execution_delay_ms = 0

execution_error_enabled = False

execution_results = {}
execution_lock = Lock()

class ErrorFault(BaseModel):
    enabled: bool

class LatencyFault(BaseModel):
    delay_ms: int

setup_observability(app, "execution-service")

class Order(BaseModel):
    symbol: str
    side: str
    quantity: int
    price: float


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/execute")
def execute_order(order: Order, x_idempotency_key: str = Header(..., alias = "X-Idempotency-Key")):
    if execution_error_enabled:
        raise HTTPException(
                status_code = 500,
                detail="Injected execution-service failure",
                )

    if execution_delay_ms > 0:
        time.sleep(execution_delay_ms / 1000)

    with execution_lock:
        if x_idempotency_key in execution_results:
            cached = execution_results[x_idempotency_key]
            return {
                **cached,
                "idempotent_replay": True,
                }

    result = {
        "status": "FILLED",
        "symbol": order.symbol,
        "quantity": order.quantity,
        "execution_price": order.price,
    }

    execution_results[x_idempotency_key] = result

    return {
        **result,
        "idempotent_replay": False,
        }

@app.post("/faults/latency")
def set_latency_fault(fault: LatencyFault):
    global execution_delay_ms

    if fault.delay_ms < 0:
        raise HTTPException(
                status_code = 400,
                detail = "delay_ms must be >= 0",
                )

    execution_delay_ms = fault.delay_ms

    return {
            "fault": "execution_latency",
            "delay_ms": execution_delay_ms,
            }

@app.post("/faults/error")
def set_error_fault(fault: ErrorFault):
    global execution_error_enabled

    execution_error_enabled = fault.enabled

    return {
        "fault": "execution_error",
        "enabled": execution_error_enabled,
    }
