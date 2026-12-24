import asyncio


ALLOWED_SERVICES = {
    "order-service",
    "risk-service",
    "execution-service",
}


async def restart_service(service: str) -> str:
    if service not in ALLOWED_SERVICES:
        return f"Unknown service: {service}"

    approval = input(
        f"Restart {service}? This changes system state. [y/N]: "
    ).strip().lower()

    if approval not in {"y", "yes"}:
        return "Restart cancelled."

    process = await asyncio.create_subprocess_exec(
        "docker",
        "compose",
        "restart",
        service,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        return (
            f"Restart failed:\n"
            f"{stderr.decode().strip()}"
        )

    return (
        f"{service} restarted successfully.\n"
        f"{stdout.decode().strip()}"
    )
