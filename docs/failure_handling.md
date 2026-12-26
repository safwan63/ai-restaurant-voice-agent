# Failure Handling & Guardrails

This document details all verified error handling, input validation, unclear speech handling, human handoff detection, and known gaps across the backend, tools, prompt, and frontend.

---

## 1. Frontend Failure Handling (`frontend/script.js`)

| Scenario | Implementation | User-Facing Behavior |
| --- | --- | --- |
| Browser lacks Web Speech API | Checks `window.SpeechRecognition \|\| window.webkitSpeechRecognition` | Displays `"Speech recognition is not supported. Use Chrome."` and retains text input fallback. |
| Speech recognition error | `recognition.onerror` handler | Updates `#status` to `"Speech error: " + event.error`. |
| Microphone session ends | `recognition.onend` handler | Restores button text to `"🎤 Start Speaking"` and re-enables `#micBtn`. |
| Empty text submission | `const message = userInput.value.trim(); if (message) ...` | Silently ignores empty/whitespace-only text input. |
| Duplicate concurrent sends | `isSending` boolean guard; disables `#sendBtn` and `#micBtn` | Prevents double-clicking Send or triggering the mic while a request is in flight. |
| Backend HTTP error (`!response.ok`) | Throws `new Error(data.detail \|\| "Request failed")` | Logs error to console and updates `#status` to `"Error: " + error.message`. |
| Network / CORS failure | `try / catch / finally` in `sendMessage()` | Always resets `isSending`, re-enables buttons, and displays error message. |
| TTS playback error | `utterance.onerror` handler | Logs error, sets `#status` to `"Speech playback failed."`, clears `currentUtterance`. |
| Overlapping speech playback | `window.speechSynthesis.cancel()` before speaking or muting | Stops previous utterance immediately so responses do not overlap. |
| XSS prevention on chat messages | `message.textContent = text` | Renders user and bot text safely as plain text rather than `innerHTML`. |

---

## 2. Backend Validation & Error Handling (`main.py`)

| Condition | Check | HTTP Status | Response |
| --- | --- | --- | --- |
| Missing `GROQ_API_KEY` | `if not client:` | `500` | `{"detail": "Groq API key is missing."}` |
| Blank / whitespace-only message | `if not request.message.strip():` | `400` | `{"detail": "Message cannot be empty."}` |
| Malformed JSON / wrong field types | FastAPI + Pydantic `ChatRequest` | `422` | Standard FastAPI validation error response |
| Unrecognized tool requested by LLM | `else: result = {"error": "Unknown tool."}` | `200` (handled via tool result) | Passed back to Groq follow-up call so assistant can respond safely |
| Groq API error, invalid tool JSON, or tool exception | `except Exception as e:` | `502` | Logs `"Agent Error: <message>"` to stdout; returns `{"detail": "AI agent failed. Please try again."}` |

---

## 3. Human Handoff Detection (`detect_handoff`)

Defined in `main.py` (lines 222–242). Before calling the LLM, the lowercased customer message is checked for any of the following **11 exact substring keywords**:

- `"speak to a human"`
- `"talk to a human"`
- `"human assistance"`
- `"real person"`
- `"talk to a person"`
- `"speak to a person"`
- `"human agent"`
- `"connect me to a receptionist"`
- `"talk to receptionist"`
- `"speak to receptionist"`
- `"customer support"`

### Behavior on Match

- Skips the Groq LLM and SQLite database entirely.
- Returns HTTP `200` with:
  ```json
  {
    "user_message": "<original message>",
    "response": "Of course! I'll flag this conversation for assistance from a human receptionist. A team member will need to contact you.",
    "status": "handoff_required",
    "handoff_required": true
  }
  ```

---

## 4. Unclear Speech Detection (`detect_unclear_input`)

Defined in `main.py` (lines 244–256). Common speech-to-text misrecognitions of `"four guests"` are caught before calling the LLM by normalizing `message.lower().strip(" .!?")` and testing **exact equality** against these **5 phrases**:

- `"four sides"`
- `"four side"`
- `"for sides"`
- `"four size"`
- `"four sights"`

### Behavior on Match

- Skips the Groq LLM and SQLite database entirely.
- Returns HTTP `200` with:
  ```json
  {
    "user_message": "<original message>",
    "response": "I didn't quite understand that. Could you please repeat or rephrase your request?",
    "status": "clarification_required",
    "handoff_required": false
  }
  ```

---

## 5. Tool-Level Validation (`tools.py`)

Validation inside `create_reservation(name, guests, date, time)` protects the database even if the LLM passes invalid values:

| Check | Rule | Error Returned to LLM |
| --- | --- | --- |
| Customer name | `not name or not name.strip()` | `{"error": "Customer name is required."}` |
| Guest count | `not isinstance(guests, int) or guests < 1` | `{"error": "Invalid guest count."}` |
| Date format | `datetime.strptime(date, "%Y-%m-%d")` | `{"error": "Invalid date. Use YYYY-MM-DD internally."}` |
| Past date | `reservation_date < today` (in `Asia/Kolkata`) | `{"error": "Reservation date is in the past. Ask the customer for a valid date."}` |
| Time format | `datetime.strptime(time, "%H:%M")` | `{"error": "Invalid time. Use HH:MM format."}` |

Note: In Python, `isinstance(True, int)` evaluates to `True`, though the JSON schema instructs the model to pass an integer.

Validation inside `check_reservation(reservation_id)`:
- Looks up the row via `get_reservation(reservation_id)`.
- If not found, returns `{"status": "error", "message": "Reservation not found."}`.

---

## 6. Prompt-Level Guardrails (`get_system_prompt`)

The system prompt instructs the LLM to:
1. Never invent a customer name, guest count, or date.
2. Require explicit confirmation after summarizing all four details before calling `create_reservation`.
3. Ask only one question at a time and never re-ask already collected information.
4. Reject past dates and accept natural language dates/times using `Asia/Kolkata` timezone context.
5. Never interpret unrelated phrases like `"four sides"` as guest counts.
6. Never claim a restaurant table is confirmed or available — only report that a reservation *request* was saved.

---

## 7. Known Failure-Handling Gaps

1. **No live escalation integration:** `handoff_required: true` sets a flag in the JSON response, but there is no email, webhook, SMS, or receptionist dashboard notification. The frontend also does not render a distinct visual handoff state.
2. **Rigid keyword/phrase lists:** `detect_handoff()` misses paraphrases (e.g., `"get me a manager"`, `"I need real staff"`). `detect_unclear_input()` uses exact equality, so longer sentences containing `"four sides"` (e.g., `"I said four sides please"`) bypass it and rely on the LLM prompt.
3. **No duplicate-reservation guard in code:** Preventing duplicate inserts on repeated confirmations relies purely on LLM instruction rather than database constraints or idempotency keys.
4. **No explicit `json.JSONDecodeError` / `TypeError` guard on tool calls:** If the LLM outputs malformed JSON arguments or unexpected keyword names, the outer `except Exception` catches it and returns HTTP `502` instead of feeding a corrective error back to the LLM.
5. **No automatic retries or backoff:** Transient Groq API timeouts or rate limits immediately return HTTP `502`.
6. **Single-turn check in `detect_handoff` / `detect_unclear_input`:** These functions inspect only the current `request.message`.
7. **No rate limiting or payload size cap:** The API does not cap request frequency or `history` array size sent by a client (though only the last 12 messages are sent to Groq).
8. **Silent `agent_error` logging:** Exceptions are printed via `print("Agent Error:", str(e))` rather than structured logging with correlation IDs or log levels.
9. **No negative/validation test coverage in `evaluation.py`:** Past date rejection, zero guest count, and malformed request handling are not exercised automatically.
