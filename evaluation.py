
import requests
import time
import statistics

API_URL = "http://127.0.0.1:8000"

results = []


def run_test(name, message, expected_keywords=None,
             expected_handoff=None):

    start = time.perf_counter()

    try:
        response = requests.post(
            f"{API_URL}/api/chat",
            json={
                "message": message,
                "history": []
            },
            timeout=60
        )

        latency = time.perf_counter() - start

        response.raise_for_status()
        data = response.json()

        answer = data.get("response", "").lower()
        
        print(f"AI Response: {answer}")

        passed = True

        if expected_keywords:
            passed = any(
                word in answer
                for word in expected_keywords
            )

        if expected_handoff is not None:
            passed = (
                passed and
                data.get("handoff_required", False)
                == expected_handoff
            )

        result = {
    "test": name,
    "passed": passed,
    "latency": latency,
    "expected_handoff": expected_handoff
}

    except Exception as error:

        result = {
            "test": name,
            "passed": False,
            "latency": 0,
            "error": str(error)
        }

    results.append(result)

    status = "PASS" if result["passed"] else "FAIL"

    print(
        f"{status} | {name} | "
        f"{result['latency']:.2f}s"
    )


# Test 1: Name collection
run_test(
    "Name Collection",
    "I want a table for four tomorrow at 8 PM.",
    expected_keywords=["name"]
)

# Test 2: Unclear information
run_test(
    "Unclear Information",
    "Four sides.",
    expected_keywords=[
        "clarify",
        "repeat",
        "didn't understand",
        "not understand",
        "say that again",
        "what do you mean",
        "could you explain"
    ]
)   

# Test 3: Human handoff
run_test(
    "Human Handoff",
    "I want to speak to a human receptionist.",
    expected_handoff=True
)

# Test 4: Normal request should not trigger handoff
run_test(
    "Normal Request",
    "I want to book a table for two tomorrow.",
    expected_handoff=False
)


# Calculate metrics
total = len(results)

passed = sum(
    1 for result in results
    if result["passed"]
)

failed = total - passed

latencies = [
    result["latency"]
    for result in results
    if result["latency"] > 0
]

average_latency = (
    statistics.mean(latencies)
    if latencies else 0
)

handoff_tests = [
    r for r in results
    if r.get("expected_handoff") is not None
]

correct_handoffs = sum(
    1 for r in handoff_tests if r["passed"]
)

handoff_accuracy = (
    correct_handoffs / len(handoff_tests) * 100
    if handoff_tests else 0
)

completion_rate = (passed / total) * 100

print("\n========== EVALUATION REPORT ==========")

print(f"Total tests: {total}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

print(f"Pass rate: {completion_rate:.2f}%")
print(f"Average response time: {average_latency:.2f}s")
print(
    f"Handoff accuracy: {handoff_accuracy:.2f}%"
)

print("=======================================")
