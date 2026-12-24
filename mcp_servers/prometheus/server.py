import httpx
from mcp.server import MCPServer

PROMETHEUS_URL = "http://localhost:9090"
METRIC_WINDOW = "20s"

SERVICE_PATHS = {
        "order-service": "/orders",
        "risk-service": "/risk/check",
        "execution-service": "/execute",
        }

mcp = MCPServer("AgenticOps Prometheus")

def run_prometheus_query(query: str) -> dict:
    response = httpx.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params = {"query": query},
            timeout = 5.0,
            )

    response.raise_for_status()

    data = response.json()

    if data["status"] != "success":
        raise RuntimeError("Prometheus qeury failed")

    return data["data"]

@mcp.tool()
def get_p95_latency(service: str) -> dict:
    """Return recent P95 business-request latency for one AgenticOps service."""

    if service not in SERVICE_PATHS:
        raise ValueError(f"Unknown service: {service}")

    path = SERVICE_PATHS[service]

    query = f'''
    histogram_quantile(
    0.95,
    sum by (le) (
        increase(
            http_request_duration_seconds_bucket{{
                service="{service}",
                path="{path}"
            }}[{METRIC_WINDOW}]
        )
    )
)
'''
    return run_prometheus_query(query)

@mcp.tool()
def get_service_health() -> dict:
    """
    Return scrape health for all AgenticOps services in one call.
    Do not call this seperately for each service.
    Takes no arguments.
    """
    return run_prometheus_query('up{job="agentic-ops"}')

#@mcp.tool()
#def query_prometheus(promql: str) -> dict:
   # """Run a read-only PromQL query when specialized tools are insufficient."""
   # return run_prometheus_query(promql)

@mcp.tool()
def get_latency_overview() -> dict:
    """
    Return interpreted P95 business latency for all AgenticOps services.
    Values are returned in milliseconds with their expected healthy baseline.
    """

    query = '''
    histogram_quantile(
        0.95,
        sum by (le, service) (
            increase(
                http_request_duration_seconds_bucket{
                    path=~"/orders|/risk/check|/execute"
                }[{METRIC_WINDOW]
            )
        )
    )
    '''

    data = run_prometheus_query(query)

    baselines = {
        "order-service": 60,
        "risk-service": 10,
        "execution-service": 10,
    }

    services = {}

    for result in data["result"]:
        service = result["metric"]["service"]
        latency_seconds = float(result["value"][1])
        latency_ms = latency_seconds * 1000

        services[service] = {
            "p95_ms": round(latency_ms, 2),
            "healthy_max_ms": baselines[service],
            "status": (
                "healthy"
                if latency_ms <= baselines[service]
                else "degraded"
            ),
        }

    return {
        "dependency_chain": [
            "order-service",
            "risk-service",
            "execution-service",
        ],
        "services": services,
    }

def extract_value(data: dict) -> float:
    results = data.get("result", [])

    if not results:
        return 0.0

    return float(results[0]["value"][1])

@mcp.tool()
def get_error_overview() -> dict:
    """
    Compare recent HTTP 5xx errors AgenticOps services.
    Returns request counts, 5xx counts, and error rates.
    """

    services = {}

    for service, path in SERVICE_PATHS.items():

        total_query = f'''
        sum(
            increase(
                http_requests_total{{
                    service="{service}",
                    path="{path}"
                }}[1m]
            )
        )
        '''

        error_query = f'''
        sum(
            increase(
                http_requests_total{{
                    service="{service}",
                    path="{path}",
                    status=~"5.."
                }}[{METRIC_WINDOW}]
            )
        )
        '''

        total = extract_value(run_prometheus_query(total_query))

        errors = extract_value(run_prometheus_query(error_query))

        if total == 0:
            status = "no_data"
            error_rate_percent = None

        else:
            error_rate = errors / total
            error_rate_percent = round(error_rate * 100, 2)
            status = "degraded" if errors > 0 else "healthy"

        services[service] = {
                "requests": round(total, 2),
                "errors_5xx": round(errors, 2),
                "error_rate_percent": error_rate_percent,
                "status": status,
                }

    degraded = [service for service, data in services.items() if data["status"] == "degraded"]

    if degraded:
        overall_status = "degraded"

    elif all(data["status"] == "no_data" for data in services.values()):
        overall_status = "insufficient_data"

    else:
        overall_status = "healthy"


    return {
            "overall_status": overall_status,
            "degraded_services": degraded,
            "dependency_chain": [
                "order-service",
                "risk-service",
                "execution-service",
                ],
            "services": services,
            }
