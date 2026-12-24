from router.router import Route, route_request


TEST_CASES = [
    ("Restart risk-service", Route.WORKFLOW),
    ("Rollback the deployment", Route.WORKFLOW),
    ("Scale order-service", Route.WORKFLOW),

    ("What is our incident escalation policy?", Route.RAG),
    ("Can the agent restart a service without approval?", Route.RAG),
    ("What does the risk-service runbook say?", Route.RAG),

    ("Why are orders slow?", Route.INVESTIGATION),
    ("Investigate high latency", Route.INVESTIGATION),
    ("Why is risk-service taking so long?", Route.INVESTIGATION),
]

def main():
    correct = 0

    for message, expected in TEST_CASES:
        predicted = route_request(message)

        passed = predicted == expected

        if passed:
            correct += 1

        print(
                f"{'PASS' if passed else 'FAIL'} | "
                f"expected={expected.value:<13} "
                f"predicted={predicted.value:<13} | "
                f"{message}"
                )

        accuracy = correct / len(TEST_CASES)

        print()
        print(f"Accuracy: {correct}/{len(TEST_CASES)} = {accuracy:.1%}")

if __name__ == "__main__":
    main()
