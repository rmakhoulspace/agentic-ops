from services.common.observability import setup_observability
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import time

app = FastAPI(title="Risk Service")

setup_observability(app, "risk-service")

risk_error_enabled = False

class ErrorFault(BaseModel):
    enabled: bool

class LatencyFault(BaseModel):
    delay_ms: int

risk_delay_ms = 0

@app.post("/faults/latency")
def set_latency_fault(fault: LatencyFault):
    global risk_delay_ms

    if fault.delay_ms < 0:
        raise HTTPException(
                status_code = 400,
                detail = "delay_ms must be >= 0",
                )
        
    risk_delay_ms = fault.delay_ms

    return {
        "fault": "risk_latency",
        "delay_ms": risk_delay_ms,
        }

class Order(BaseModel):
    symbol: str
    side: str
    quantity: int
    price: float

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/risk/check")
def check_risk(order: Order):
    if risk_error_enabled:
        raise HTTPException(
                status_code = 500,
                detail = "Injected risk-service failure",
                )

    if risk_delay_ms > 0:
        time.sleep(risk_delay_ms / 1000)

    notional = order.quantity * order.price

    if notional > 100_000:
        return {
                "approved": False,
                "reason": "Order exceeds maximum notional value.",
                }

    return {
            "approved": True,
            "reason": None,
            }
    
@app.post("/faults/error")
def set_error_fault(fault: ErrorFault):
    global risk_error_enabled

    risk_error_enabled = fault.enabled

    return {
        "fault": "risk_error",
        "enabled": risk_error_enabled,
    }
