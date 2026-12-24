import subprocess
from pathlib import Path

from mcp.server import MCPServer

mcp = MCPServer("AgenticOps logs")

PROJECT_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_SERVICES = {
        "order-service",
        "risk-service",
        "execution-service",
        }

@mcp.tool()
def get_recent_logs(service: str, lines: int = 50) -> dict:
    """
    Return recent application logs for one AgenticOps service.
    Prometheus scrape and health-check noise is executed.
    """

    if service not in ALLOWED_SERVICES:
        raise ValueError(f"unknown service: {service}")

    # Prevent the agent from requesting an excessive amount of logs
    lines = max(1, min(lines, 200))

    result = subprocess.run(
            [
                "docker",
                "compose",
                "logs",
                "--no-color",
                "--timestamps",
                "--since",
                "30s",
                "--tail",
                "500",
                service,
                ],
            cwd = PROJECT_ROOT,
            capture_output = True,
            text = True,
            )

    if result.returncode != 0:
        raise RuntimeError(
                f"Failed to retrieve logs: {result.stderr.strip()}"
                )

    useful_logs = []

    for line in result.stdout.splitlines():
        if not line.strip():
            continue

        # Ignore observability noise
        if "/metrics" in line:
            continue

        if "/health" in line:
            continue

        useful_logs.append(line)

    useful_logs = useful_logs[-lines:]

    return {
            "service": service,
            "line_count": len(useful_logs),
            "logs": useful_logs,
            }
