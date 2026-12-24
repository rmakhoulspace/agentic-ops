from enum import Enum

class Route(str, Enum):
    WORKFLOW = "workflow"
    RAG = "rag"
    INVESTIGATION = "investigation"

def route_request(message: str) -> Route:
    text = message.lower().strip()

    rag_keywords = [
            "policy",
            "runbook",
            "procedure",
            "documentation",
            "escalation",
            "approval",
            "allowed",
            "can the agent",
            "should the agent",
            "how do",
            "what is",
            ]
    if any(word in text for word in rag_keywords):
        return Route.RAG

    workflow_keywords = [
            "restart",
            "scale",
            "deploy",
            "rollback",
            ]

    if any(text.startswith(command) for command in workflow_keywords):
        return Route.WORKFLOW

    return Route.INVESTIGATION
