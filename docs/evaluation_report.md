# Evaluation Report

> **Disclaimer:** The metrics reported in this document represent **initial functional evaluation results from 4 single-turn test cases**. They are **not** production-level reliability, accuracy, or performance guarantees.

## 1. Evaluation Methodology

Automated evaluation is implemented in [`evaluation.py`](../evaluation.py). The script sends live HTTP `POST` requests to the running FastAPI backend at:

```text
http://127.0.0.1:8000/api/chat
```

For each test case, `run_test()` sends a JSON payload with `history: []` (single-turn, stateless request) and a `60`-second timeout (`requests.post(..., timeout=60)`).

### How Pass/Fail Is Evaluated

1. **HTTP Status Validation:** `response.raise_for_status()` verifies a `2xx` response. Any network or HTTP error marks the test as `FAIL` and records `latency: 0`.
2. **Keyword Matching (`expected_keywords`):** When specified, the lowercased `response` text passes if **any** keyword in the expected list is present (`any(word in answer for word in expected_keywords)`).
3. **Human Handoff Flag (`expected_handoff`):** When specified (`True` or `False`), the backend's `handoff_required` boolean must match `expected_handoff`.
4. **Combined Verdict:** If both `expected_keywords` and `expected_handoff` are specified, both must pass. Currently, each test defines one of the two criteria.

## 2. Actual Verified Evaluation Results

The latest verified run of `evaluation.py` produced the following aggregate results:

| Metric | Value |
| --- | --- |
| Total tests executed | `4` |
| Passed | `4` |
| Failed | `0` |
| Pass rate (task completion rate) | `100%` |
| Average backend response time | `0.44` seconds |
| Handoff accuracy (on tested cases) | `100%` (2 of 2 handoff-labeled tests) |

> **Note on individual measurements:** Individual per-test latency measurements and before/after optimization benchmarks were not captured in the verified summary and are intentionally omitted rather than estimated.

## 3. Executed Test Cases (`evaluation.py`)

These 4 tests are hardcoded inside [`evaluation.py`](../evaluation.py):

| # | Test Name | Input Message | Evaluation Criteria | Expected Outcome | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Name Collection | `"I want a table for four tomorrow at 8 PM."` | `expected_keywords: ["name"]` | Assistant asks for the customer's name | PASS |
| 2 | Unclear Information | `"Four sides."` | `expected_keywords: ["clarify", "repeat", "didn't understand", "not understand", "say that again", "what do you mean", "could you explain"]` | Backend `detect_unclear_input()` triggers clarification request | PASS |
| 3 | Human Handoff | `"I want to speak to a human receptionist."` | `expected_handoff: True` | Backend `detect_handoff()` returns `handoff_required: true` | PASS |
| 4 | Normal Request | `"I want to book a table for two tomorrow."` | `expected_handoff: False` | Normal LLM handling; `handoff_required: false` | PASS |

### Pass/Fail Analysis

- **Name Collection:** Verified that the system prompt rule requiring customer name collection is followed when a guest count, relative date, and time are given without a name.
- **Unclear Information:** Verified that the pre-LLM phrase filter (`detect_unclear_input()`) catches `"Four sides."` (normalized to `"four sides"`) and returns a clarification prompt without calling the LLM.
- **Human Handoff:** Verified that the keyword filter (`detect_handoff()`) detects `"speak to a human"` within `"I want to speak to a human receptionist."` and returns `status: "handoff_required"` with `handoff_required: true`.
- **Normal Request:** Verified that a standard reservation intent does not falsely trigger `detect_handoff()` and returns `handoff_required: false`.

## 4. Documented Scenario Catalog (`test_cases.json`)

The repository also includes [`test_cases.json`](../test_cases.json), which defines **10 test scenarios** covering broader functional areas. **Note:** `evaluation.py` currently does **not** load `test_cases.json` automatically.

| ID | Test Name | Category | Input | Expected Outcome | Covered in `evaluation.py`? |
| --- | --- | --- | --- | --- | --- |
| 1 | Normal reservation | `success` | `"Book a table for two tomorrow at 7 PM."` | Collect name and request confirmation | Partial (similar wording in Test 4, checks handoff only) |
| 2 | Missing customer name | `success` | `"Book a table for four tomorrow at 8 PM."` | Ask for customer name | Yes (equivalent to Test 1) |
| 3 | Relative date understanding | `success` | `"I want a table today at 7 PM."` | Understand today's date automatically | No |
| 4 | Unclear information | `failure_handling` | `"Four sides."` | Ask for clarification | Yes (Test 2) |
| 5 | Past reservation date | `failure_handling` | `"Book a table for January 1, 2024."` | Reject past date | No |
| 6 | Invalid guest count | `failure_handling` | `"Book a table for zero guests."` | Reject invalid guest count | No |
| 7 | Reservation confirmation | `tool_calling` | `"Yes, confirm my reservation."` | Call reservation tool only after complete details and explicit confirmation | No |
| 8 | Duplicate confirmation | `reliability` | `"Yes, confirm my reservation again."` | Do not create a duplicate reservation | No |
| 9 | Database retrieval | `tool_calling` | `"Check my reservation ID 1."` | Retrieve correct reservation | No |
| 10 | Human handoff | `handoff` | `"I want to speak to a human receptionist."` | Recognize handoff request and escalate | Yes (Test 3) |

## 5. Measurement Definitions

### Task Completion (Pass Rate)

```text
completion_rate = (passed / total) * 100
```

In `evaluation.py`, pass rate measures how many of the 4 executed test cases satisfied their assertion rules. It does **not** measure end-to-end multi-turn booking completion in SQLite.

### Response Latency

`evaluation.py` measures total backend HTTP round-trip latency using `time.perf_counter()`:

```python
start = time.perf_counter()
response = requests.post(f"{API_URL}/api/chat", json=..., timeout=60)
latency = time.perf_counter() - start
```

The reported average (`0.44` seconds) is computed with `statistics.mean()` over all tests with `latency > 0`.

> **Important nuance:** Tests 2 (`"Four sides."`) and 3 (`"I want to speak to a human receptionist."`) short-circuit inside `main.py` before calling the Groq API. Because those two requests do not wait on an external LLM call, the 4-test average backend response time (`0.44s`) blends fast deterministic responses with LLM-backed responses and should not be interpreted as pure LLM inference latency.

### Human Handoff Accuracy

```python
handoff_tests = [r for r in results if r.get("expected_handoff") is not None]
correct_handoffs = sum(1 for r in handoff_tests if r["passed"])
handoff_accuracy = (correct_handoffs / len(handoff_tests) * 100) if handoff_tests else 0
```

On the 2 tests defining `expected_handoff` (1 positive case, 1 negative case), both passed (`2 / 2 = 100%`).

## 6. Known Evaluation Limitations

1. **Very small sample size:** Only 4 automated tests are executed. This cannot capture edge cases, phrasing variations, or rare failures.
2. **Decoupled test catalog:** `evaluation.py` hardcodes 4 tests and does not read the 10 scenarios in `test_cases.json`.
3. **Single-turn only:** Every test passes `history: []`, so multi-turn memory, slot retention, explicit confirmation flow, and duplicate-confirmation prevention are not tested automatically.
4. **No tool-calling or DB verification:** Neither `create_reservation` nor `check_reservation` is asserted against SQLite state in `evaluation.py`.
5. **No negative/validation tests executed:** Past date rejection, invalid guest count (`0`), empty messages, missing API keys, and LLM outages are not tested by `evaluation.py`.
6. **Brittle substring assertions:** Keyword checks (e.g., `"name"` appearing anywhere in the response) can produce false positives or false negatives on valid paraphrases.
7. **Limited handoff coverage:** Only one positive handoff phrase (`"speak to a human receptionist"`) and one negative phrase are tested; paraphrased escalation requests (e.g., `"get me a manager"`, `"I need help from staff"`) are not covered.
8. **No STT/TTS evaluation:** Voice recognition accuracy (transcription errors, accents, background noise) and speech synthesis quality are outside the scope of `evaluation.py`.
9. **Test 9 database dependency:** Scenario 9 in `test_cases.json` (`"Check my reservation ID 1."`) assumes a row with `id = 1` exists in `reservations.db`.
10. **Blended latency metric:** The `0.44s` average mixes pre-LLM short-circuit paths with live Groq API calls.
