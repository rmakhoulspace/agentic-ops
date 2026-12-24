import asyncio
import sys

from router.router import Route, route_request
from agent.investigator import investigate
from rag.answer import answer_rag
from workflows.restart_service import restart_service

async def handle_workflow(message: str):
    text = message.lower().strip()

    if text.startswith("restart "):
        service = text.removeprefix("restart ").strip()

        result = await restart_service(service)

        print("\nWorkflow Result:")
        print(result)
        return

    print("[workflow] Unsupported workflow.")

async def handle_request(message: str):
    route = route_request(message)

    print(f"[router] selected: {route.value}")

    if route == Route.INVESTIGATION:
        await investigate(message)
        return

    if route == Route.RAG:
        answer = await answer_rag(message)

        print("\nRAG Answer:")
        print(answer)
        return

    if route == Route.WORKFLOW:
        await handle_workflow(message)
        return

async def main():
    if len(sys.argv) < 2:
        print('Usage: python -m router.main "your request"')
        return

    message = " ".join(sys.argv[1:])

    await handle_request(message)

if __name__ == "__main__":
    asyncio.run(main())
