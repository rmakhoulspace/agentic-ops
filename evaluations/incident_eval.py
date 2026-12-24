import asyncio
import subprocess

import httpx

from agent.investigator import investigate

TEST_CASES = [
    {
        "name": "risk latency",
        "fault_type": "latency",
        "service": "risk-service",
        "delay_ms": 800,
        "prompt": "Orders are unusually slow. Investigate the incident.",
        "expected": "risk-service",
    },
    {
        "name": "execution latency",
        "fault_type": "latency",
        "service": "execution-service",
        "delay_ms": 800,
        "prompt": "Orders are unusually slow. Investigate the incident.",
        "expected": "execution-service",
    },
    {
        "name": "risk unavailable",
        "fault_type": "availability",
        "service": "risk-service",
        "prompt": "risk-service appears to be unavailable. Investigate.",
        "expected": "risk-service",
    },
    {
        "name": "execution unavailable",
        "fault_type": "availability",
        "service": "execution-service",
        "prompt": "execution-service appears to be unavailable. Investigate.",
        "expected": "execution-service",
    },

    {

        "name": "risk 5xx",
        "fault_type": "error",
        "service": "risk-service",
        "prompt": "Orders are returning HTTP 500 errors. Investigate.",
        "expected": "risk-service",
    },

    {
        
        "name": "execution 5xx",
        "fault_type": "error",
        "service": "execution-service",
        "prompt": "Orders are returning HTTP 500 errors. Investigate.",
        "expected": "execution-service",
    },
]

ORDER = {
    "symbol": "AAPL",
    "side": "BUY",
    "quantity": 10,
    "price": 250.0,
}

FAULT_URLS = {
    "risk-service":
        "http://risk-service:8001/faults/latency",

    "execution-service":
        "http://execution-service:8002/faults/latency",
}

ERROR_FAULT_URLS = {
    "risk-service":
        "http://risk-service:8001/faults/error",

    "execution-service":
        "http://execution-service:8002/faults/error",
}

def reset_services():
    result = subprocess.run(
        [
            "docker",
            "compose",
            "restart",
            "order-service",
            "risk-service",
            "execution-service",
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print(result.stderr)
        raise RuntimeError("Failed to reset services")

    print("[eval] services reset")

def set_latency_fault(service: str, delay_ms: int):
    if service not in FAULT_URLS:
        raise ValueError(f"Unsupported fault service: {service}")

    url = FAULT_URLS[service]

    script = (
        "import httpx; "
        f"r=httpx.post('{url}', "
        f"json={{'delay_ms': {delay_ms}}}); "
        "r.raise_for_status(); "
        "print(r.json())"
    )

    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "order-service",
            "python",
            "-c",
            script,
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print("[fault] command failed")
        print("stdout:", result.stdout)
        print("stderr:", result.stderr)
        raise RuntimeError("Failed to set latency fault")

    print(f"[fault] {result.stdout.strip()}")

async def generate_traffic(stop_event: asyncio.Event):
    async with httpx.AsyncClient(timeout=5.0) as client:
        while not stop_event.is_set():
            try:
                await client.post(
                    "http://localhost:8000/orders",
                    json=ORDER,
                )
            except Exception as exc:
                print(f"[traffic] request failed: {exc}")

            await asyncio.sleep(1)


def extract_root_cause(diagnosis: str | None) -> str | None:
    if not diagnosis:
        return None

    for line in diagnosis.splitlines():
        if line.lower().startswith("root_cause:"):
            return line.split(":", 1)[1].strip().lower()

    return None

async def run_case(case: dict):
    print(f"\n=== {case['name']} ===")

    # Clean state for every experiment.
    reset_services()

    # Give Prometheus time to scrape the restarted services.
    await asyncio.sleep(10)

    if case["fault_type"] == "latency":
        set_latency_fault(
                case["service"],
                case["delay_ms"],
                )
    elif case["fault_type"] == "availability":
        stop_service(case["service"])
        await asyncio.sleep(10)

    elif case["fault_type"] == "error":
        set_error_fault(case["service"], True)

    stop_event = asyncio.Event()

    traffic_task = asyncio.create_task(
        generate_traffic(stop_event)
    )

    result = None

    try:
        print("[eval] generating fresh traffic...")
        await asyncio.sleep(20)

        result = await investigate(case["prompt"])

    finally:
        stop_event.set()
        await traffic_task

        if case["fault_type"] == "latency":
            set_latency_fault(case["service"], 0)

        elif case["fault_type"] == "availability":
            start_service(case["service"])
            await asyncio.sleep(5)
        
        elif case["fault_type"] == "error":
            set_error_fault(case["service"], False)

    predicted = extract_root_cause(result["diagnosis"])

    return {
        "name": case["name"],
        "expected": case["expected"],
        "predicted": predicted,
        "correct": predicted == case["expected"],
        "tool_calls": result["tool_calls"],
        "latency_seconds": result["latency_seconds"],
    }

def stop_service(service: str):
    result = subprocess.run(
            [
                "docker",
                "compose",
                "stop",
                service,
                ],
            capture_output = True,
            text = True,
            )

    if result.returncode != 0:
        raise RuntimeError(
                f"Failed to stop {service}: {result.stderr}"
                )

    print(f"[fault] stopped {service}")

def start_service(service: str):
    result = subprocess.run(
            [
                "docker",
                "compose",
                "start",
                service,
                ],
            capture_output = True,
            text = True,
            )

    if result.returncode != 0:
        raise RuntimeError(
                f"Failed to start {service}: {result.stderr}"
                )

    print(f"[fault] started {service}")

def set_error_fault(service: str, enabled: bool):
    if service not in ERROR_FAULT_URLS:
        raise ValueError(f"Unsupported error-fault service: {service}")

    url = ERROR_FAULT_URLS[service]

    script = (
        "import httpx; "
        f"r=httpx.post('{url}', "
        f"json={{'enabled': {enabled}}}); "
        "r.raise_for_status(); "
        "print(r.json())"
    )

    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "order-service",
            "python",
            "-c",
            script,
        ],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print("[fault] command failed")
        print("stdout:", result.stdout)
        print("stderr:", result.stderr)
        raise RuntimeError("Failed to set error fault")

    print(f"[fault] {result.stdout.strip()}")

async def main():
    results = []

    for case in TEST_CASES:
        result = await run_case(case)
        results.append(result)

    print("\n=== Evaluation Summary ===")

    for result in results:
        print(
            f"{'PASS' if result['correct'] else 'FAIL'} | "
            f"{result['name']} | "
            f"expected={result['expected']} | "
            f"predicted={result['predicted']} | "
            f"tools={result['tool_calls']} | "
            f"time={result['latency_seconds']}s"
        )

    correct = sum(
        result["correct"]
        for result in results
    )

    avg_tools = sum(
        result["tool_calls"]
        for result in results
    ) / len(results)

    avg_latency = sum(
        result["latency_seconds"]
        for result in results
    ) / len(results)

    print()
    print(
        f"Root-cause accuracy: "
        f"{correct}/{len(results)} = "
        f"{correct / len(results):.1%}"
    )
    print(f"Average tool calls: {avg_tools:.2f}")
    print(f"Average investigation time: {avg_latency:.2f}s")

if __name__ == "__main__":
    asyncio.run(main())
