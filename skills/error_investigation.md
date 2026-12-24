# Application Error Investigation Skill

Use this procedure when requests are failing with HTTP 5xx errors.

1. Call `get_error_overview` first.
2. Use the error overview as the primary evidence source.
3. Identify which services are producing their own 5xx responses.
4. Follow the dependency chain:
   order-service -> risk-service -> execution-service.
5. If order-service and a downstream service both show 5xx errors,
   prefer the downstream service as the likely root cause.
6. Inspect recent logs only for the likely root-cause service if additional
   evidence is useful.
7. Do NOT call latency tools for a 5xx investigation unless the user also
   reports a latency problem.
8. Do NOT fetch logs for every service.
9. NaN or missing latency data is not evidence of degradation.
10. If get_error_overview provides enough evidence, conclude immediately.
11. Never perform remediation during investigation.

Final output:

FINAL:
root_cause: <order-service | risk-service | execution-service | none>
summary: <concise evidence-based explanation>
