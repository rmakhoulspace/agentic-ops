# Latency Investigation Skill

Use this procedure when users report slow requests or high latency.

1. Start with `get_latency_overview`.
2. Compare each service against its own healthy baseline.
3. Follow the dependency chain:
   order-service -> risk-service -> execution-service.
4. If a downstream service is degraded, treat elevated order-service
   latency as potentially propagated from that dependency.
5. Use `get_p95_latency` only when additional confirmation is useful.
6. Inspect recent logs only for a service that metrics indicate is degraded.
7. Do not retrieve logs from every service unnecessarily.
8. If metrics contain no recent data, do not invent a root cause.
9. If all services are within healthy baselines, root cause is `none`.
10. Never perform remediation during investigation.

Final output:

FINAL:
root_cause: <order-service | risk-service | execution-service | none>
summary: <concise evidence-based explanation>
