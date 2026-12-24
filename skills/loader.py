from pathlib import Path

SKILLS_DIR = Path(__file__).parent

def load_skill(name: str) -> str:
    path = SKILLS_DIR / f"{name}.md"

    if not path.exists():
        raise ValueError(f"Unknown skill: {name}")

    return path.read_text()

def select_skill(problem: str) -> str:
    text = problem.lower()

    availability_terms = [
            "down",
            "unavailable",
            "not responding",
            "connection refused",
            "failing",
            "outage",
            ]

    error_terms = [
            "500",
            "5xx",
            "error",
            "errors",
            "failing",
            "failed",
            ]

    if any(term in text for term in availability_terms):
        return "service_availability"

    if any(term in text for term in error_terms):
        return "error_investigation"

    return "latency_investigation"
