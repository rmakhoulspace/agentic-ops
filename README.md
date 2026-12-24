# AgenticOps

An agentic operations platform for a simulated distributed trading system, combining microservices, observability, automated incident investigation, and resilient infrastructure.

## Architecture

![AgenticOps Architecture]([agentic-ops/AgenticOps Architecture Diagram.png](https://github.com/rmakhoulspace/agentic-ops/blob/main/AgenticOps%20Architecture%20Diagram.png))

## Features

- **Microservices:** Order management, risk validation, and trade execution using FastAPI.
- **Agentic orchestration:** Intelligent routing between incident investigation, RAG, and deterministic workflows.
- **MCP integration:** Dynamic tool discovery for metrics and log analysis.
- **Operational skills:** Latency, availability, and application error investigation.
- **Observability:** Prometheus, Grafana, structured logging, and request correlation.
- **Resilience:** Timeouts, bounded retries, idempotency, circuit breakers, and fault injection.
- **Remediation:** Human-approved operational workflows.
- **Infrastructure:** Docker Compose and Kubernetes.

## Technology Stack

| Layer | Technologies |
|---|---|
| Application | Python, FastAPI, HTTPX |
| AI | Ollama, Qwen3 8B, Nomic Embed |
| Agentic tooling | MCP, RAG, Operational Skills |
| Observability | Prometheus, Grafana |
| Infrastructure | Docker, Kubernetes, k3d |

## Getting Started

### Docker Compose

```bash
docker compose up -d --build

ollama pull qwen3:8b
ollama pull nomic-embed-text
```

Ensure the project's Python dependencies are installed before running the agentic components.

Submit a simulated order:

```bash
curl -X POST http://localhost:8000/orders \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: demo-1" \
  -d '{"symbol":"AAPL","side":"BUY","quantity":10,"price":250.0}'
```

| Endpoint | URL |
|---|---|
| Order API | http://localhost:8000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |

### Kubernetes

Create a local cluster and import the application images:

```bash
k3d cluster create agentic-ops

docker compose build order-service risk-service execution-service

k3d image import \
  agentic-ops-order-service:latest \
  agentic-ops-risk-service:latest \
  agentic-ops-execution-service:latest \
  -c agentic-ops
```

Deploy the application:

```bash
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/configmap.yaml
kubectl apply -f k8s/base/risk.yaml
kubectl apply -f k8s/base/execution.yaml
kubectl apply -f k8s/base/order.yaml

kubectl -n agentic-ops get pods
```

Expose the order service locally:

```bash
kubectl -n agentic-ops port-forward svc/order-service 18000:8000
```

The Kubernetes deployment includes service discovery, ConfigMaps, readiness and liveness probes, and resource constraints.

## Evaluation

The system was evaluated using synthetic traffic and injected infrastructure and application faults.

| Metric | Result |
|---|---:|
| Router classification accuracy | 100% (9/9) |
| Incident diagnosis accuracy | 83.3% (5/6) |
| Average tool calls per investigation | 2.67 |
| Average investigation latency | 11.42 s |
| Dependency failure response time | 3.24 s |
| Open circuit response time | 28 ms |
| Fail-fast response time reduction | 99.1% |
| Kubernetes pod replacement | Passed |
| Kubernetes end-to-end order processing | Passed |

## Limitations

- Evaluation uses synthetic workloads and a limited number of incident scenarios.
- Incident evaluation predates the final resilience changes.
- Idempotency and circuit-breaker state are maintained in memory.
- Half-open circuit recovery without a restart and concurrent probe handling require further validation.
- The full agentic stack runs under Docker Compose, while Kubernetes deployment covers the application microservices.

## Author

Riad Makhoul
