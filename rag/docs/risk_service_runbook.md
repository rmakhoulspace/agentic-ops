# Risk Service Runbook

The risk-service performs risk validation before an order can proceed to
execution.

Its normal P95 latency under the synthetic workload is below 10 ms.

If risk-service latency increases significantly, order-service latency will
also increase because order-service waits for the risk check to complete.

When investigating risk-service latency:

1. Verify that the service is reachable.
2. Compare risk-service P95 latency against its normal baseline.
3. Verify whether execution-service remains healthy.
4. Inspect logs and resource utilization if the risk-service itself is slow.

A slow risk-service with a healthy execution-service indicates that the
risk-service is likely the downstream bottleneck.
