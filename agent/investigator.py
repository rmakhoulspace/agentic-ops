import asyncio
import json
import time

from mcp import Client
from ollama import AsyncClient

from mcp_servers.logs.server import mcp as logs_mcp
from mcp_servers.prometheus.server import mcp as prometheus_mcp

from skills.loader import load_skill, select_skill

MODEL = "qwen3:8b"

SYSTEM_PROMPT = """
You are an incident investigation agent for AgenticOps.

The system contains:
- order-service
- risk-service
- execution-service

Service dependency path:
order-service -> risk-service -> execution-service

Your job is to investigate incidents using the available observability tools.

Rules:
- Follow the selected operational skill.
- Use tools to gather evidence before identifying a root cause.
- Do not perform remediation.
- Do not invent a root cause when evidence is insufficient.
- Avoid redundant tool calls.
- Prometheus up == 1 means reachable; up == 0 means unavailable.
- Logs are supporting evidence and should only be retrieved when useful.
- Base your conclusion on current evidence rather than stale historical metrics.

When the investigation is complete, use exactly this format:

FINAL:
root_cause: <order-service, risk-service, execution-service, or none>
summary: <concise evidence-based explanation>

"""
def mcp_tools_to_ollama(mcp_tools):
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema,
            },
        }
        for tool in mcp_tools
    ]


def serialize_tool_result(result) -> str:
    if result.structured_content is not None:
        return json.dumps(result.structured_content)

    text_parts = []

    for block in result.content:
        if hasattr(block, "text"):
            text_parts.append(block.text)

    return "\n".join(text_parts)


async def investigate(problem: str):

    start_time = time.perf_counter()
    tool_call_count = 0

    skill_name = select_skill(problem)
    skill = load_skill(skill_name)

    print(f"[skill] selected: {skill_name}")

    instructions = f"""
    {SYSTEM_PROMPT}

    Operational skill to follow:

    {skill}
    """
    
    ollama = AsyncClient()

    async with (
            Client(prometheus_mcp) as prometheus_client,
            Client(logs_mcp) as logs_client,
            ):

        # Ask MCP what tools actually exist.
        prometheus_result = await prometheus_client.list_tools()
        logs_result = await logs_client.list_tools()

        all_mcp_tools = (prometheus_result.tools + logs_result.tools)

        tools = mcp_tools_to_ollama(all_mcp_tools)
        
        tool_clients = {}

        for tool in prometheus_result.tools:
            tool_clients[tool.name] = prometheus_client

        for tool in logs_result.tools:
            tool_clients[tool.name] = logs_client

        print("Available MCP tools:")
        for tool in all_mcp_tools:
            print(f"  - {tool.name}")

        messages = [
            {
                "role": "system",
                "content": instructions,
            },
            {
                "role": "user",
                "content": problem,
            },
        ]

        max_rounds = 12
        seen_calls = set()

        for _ in range(max_rounds):

            response = await ollama.chat(
                model=MODEL,
                messages=messages,
                tools=tools,
                think=False,
            )

            messages.append(response.message)

            tool_calls = response.message.tool_calls or []

            if not tool_calls:
                content = (response.message.content or "").strip()

                if content.startswith("FINAL:"):
                    elapsed = time.perf_counter() - start_time

                    print("\nDiagnosis:")
                    print(content)

                    return {
                            "diagnosis": content,
                            "tool_calls": tool_call_count,
                            "latency_seconds": round(elapsed, 2),
                            }

                messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Continue the investigation now. "
                                "Do not describe what you intend to do. "
                                "Call the required tool. "
                                "Only finish when you can respond with FINAL:"
                                ),
                            }
                        )
            for tool_call in tool_calls:
                name = tool_call.function.name
                arguments = dict(tool_call.function.arguments)

                call_key = (
                    name,
                    json.dumps(arguments, sort_keys=True),
                )

                if call_key in seen_calls:
                    messages.append(
                        {
                        "role": "user",
                        "content": (
                            f"You already called {name} with these arguments. "
                            "Do not repeat the same tool call. "
                            "Use the evidence already collected and either investigate "
                            "something different or return FINAL:"
                            ),
                        }
                    )
                    continue

                seen_calls.add(call_key)
                tool_call_count += 1

                print(f"\n[agent] calling {name}")
                print(f"[agent] arguments: {arguments}")
                
                client = tool_clients[name]

                result = await client.call_tool(
                    name,
                    arguments,
                    )

                output = serialize_tool_result(result)

                print(f"[tool] {output}")

                messages.append(
                    {   
                    "role": "tool",
                    "tool_name": name,
                    "content": output,
                    }
                )



if __name__ == "__main__":
    asyncio.run(
        investigate(
            "Orders are returning HTTP 500 errors. Investigate."
        )
    )
