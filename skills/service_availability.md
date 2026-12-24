# Service Availability Investigation Skill

Use this procedure when a user reports that a service is unavailable,
requests are failing, or a dependency may be down.

1. Start with `get_service_health`.
2. Identify any service whose Prometheus `up` value is 0.
3. Follow the dependency chain:
   order-service -> risk-service -> execution-service.
4. If a downstream service is unavailable, consider failures in
   order-service as potentially propagated from that dependency.
5. Inspect recent logs for the unavailable or failing service.
6. Do not inspect every service unless necessary.
7. Do not confuse high latency with unavailability.
8. If all services are reachable, do not claim an availability failure.
9. Never perform remediation during investigation.

- Prometheus `up == 0` is direct evidence that the service is currently unreachable.
- Older successful requests do not contradict a current `up == 0` signal.
- Log messages such as "Shutting down", "Application shutdown complete",
  or "Finished server process" support a service-unavailable diagnosis.
- Do not interpret historical 200 OK requests as proof that a service is currently healthy.

Final output:

FINAL:
root_cause: <order-service | risk-service | execution-service | none>
summary: <concise evidence-based explanation>
