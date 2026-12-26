# Latency Analysis

This document maps every latency component in the **AI Restaurant Voice Agent** to its exact source location, distinguishes what is currently measured versus unmeasured, and outlines practical optimization opportunities without changing the existing application code.

## 1. End-to-End Pipeline Breakdown

A complete voice interaction passes through the following stages:

```text
Customer Audio
  └─> [1] Speech-to-Text (Browser Web Speech API)
        └─> [2] Frontend-to-Backend HTTP Request
              └─> [3] Pre-LLM Guardrails (detect_handoff / detect_unclear_input)
                    └─> [4] Groq LLM Call #1 (Intent & Optional Tool Selection)
                          └─> [5] Python Tool Execution + SQLite Read/Write (optional)
                                └─> [6] Groq LLM Call #2 (Tool Result Explanation, optional)
              └─> [7] Backend-to-Frontend HTTP Response
        └─> [8] Text-to-Speech Synthesis & Audio Playback (Browser speechSynthesis)
```

## 2. Measurement Status by Component

| Latency Component | Where It Happens | Currently Measured? | Verified Metric | Notes |
| --- | --- | --- | --- | --- |
| **Speech-to-Text (STT)** | `frontend/script.js` (`SpeechRecognition`, lines 23–50) | **No** | Not measured | Runs inside the browser (`onstart` → `onresult`). No timing instrumentation exists. |
| **Pre-LLM Guardrails** | `main.py` (`detect_handoff`, `detect_unclear_input`, lines 277–299) | **No** | Not measured | Pure in-memory Python string matching; fast, but uninstrumented. |
| **LLM Response (Call #1)** | `main.py` (`client.chat.completions.create`, lines 326–333) | **No** | Not measured | Remote API call to Groq (`openai/gpt-oss-120b`, `max_completion_tokens=500`). |
| **Tool Execution & SQLite I/O** | `main.py` (lines 342–363), `tools.py`, `database.py` | **No** | Not measured | Covers `json.loads()`, input validation, and synchronous `sqlite3` open/query/commit/close. |
| **LLM Follow-Up (Call #2)** | `main.py` (`client.chat.completions.create`, lines 366–371) | **No** | Not measured | Triggered **only** when `message.tool_calls` is non-empty (`max_completion_tokens=300`). |
| **Text-to-Speech (TTS)** | `frontend/script.js` (`speakResponse`, lines 142–175) | **No** | Not measured | Runs inside the browser via `window.speechSynthesis`. No timing from request to `onstart`/`onend`. |
| **Total Backend HTTP Response** | `evaluation.py` (`time.perf_counter()`, lines 14–26) | **Yes** | **0.44s average** (4 initial tests) | End-to-end client-side HTTP `POST /api/chat` duration over localhost. |

> **No fabricated figures:** Only the aggregate `0.44` second average backend response time from the 4-test `evaluation.py` run is verified. All component-level latencies above require additional instrumentation before numbers can be reported.

## 3. Code-Level Observations Affecting Latency

### A. Blended vs. Path-Specific Backend Latency
In `evaluation.py`, the 4 tested requests follow **two** different backend paths:
- **Short-circuit path (Tests 2 & 3):** `detect_unclear_input()` and `detect_handoff()` return immediately without contacting Groq.
- **Single-LLM-call path (Tests 1 & 4):** Calls `client.chat.completions.create(...)` once.
- **Two-LLM-call path (not run in `evaluation.py`):** When `create_reservation` or `check_reservation` is invoked, `main.py` performs a second sequential Groq API call to summarize the tool result.

Because `evaluation.py` averages all 4 tests together, the `0.44s` mean reflects a mix of short-circuit and single-LLM-call paths.

### B. Sequential Synchronous Operations in FastAPI
- `chat()` in `main.py` is declared as a synchronous function (`def chat`), which FastAPI runs in a threadpool.
- `connect_db()` in `database.py` opens a new SQLite connection per operation (`save_reservation` and `get_reservation`) and closes it afterward.
- `client.chat.completions.create()` uses the synchronous Groq client without streaming, so the frontend receives nothing until the entire completion (or both completions during tool calling) finishes.
- `frontend/script.js` passes the full `conversationHistory` array on each request, though the backend slices `request.history[-12:]`.

### C. Client-Side Speech Factors
- **STT (`SpeechRecognition`):** Configured with `continuous = false` and `interimResults = false` (`lang = "en-IN"`). The user must finish speaking and wait for the browser's end-of-speech silence detection before `onresult` fires.
- **TTS (`speechSynthesis`):** Playback starts only after the complete HTTP response JSON arrives. Utterance generation latency depends on browser engine and OS voice selection.

## 4. How to Add Instrumentation (Recommended Future Work)

Without changing behavior, each stage could be measured independently:

1. **Backend stage timing (`main.py`):**
   - Wrap pre-checks, Groq call #1, tool execution loop, and Groq call #2 with `time.perf_counter()`.
   - Log structured timings per request or return them in a debug/metadata field (e.g., `timings_ms`) when running evaluations.
2. **Database timing (`database.py`):**
   - Measure connection open + query execution + commit duration inside `save_reservation()` and `get_reservation()`.
3. **Frontend speech timing (`frontend/script.js`):**
   - **STT:** Record `performance.now()` on `recognition.onstart` and `recognition.onresult` (or end-of-speech).
   - **TTS:** Record `performance.now()` immediately before `window.speechSynthesis.speak()` and inside `utterance.onstart` (time-to-first-audio) and `utterance.onend` (playback duration).
   - **End-to-end voice turn:** Track from speech end (`onresult`) to `utterance.onstart`.
4. **Separate evaluation buckets (`evaluation.py`):**
   - Report `p50`, `p95`, `min`, `max`, and `mean` separately for:
     - Short-circuit guardrail paths (`handoff_required`, `clarification_required`)
     - Single-LLM-call turns (no tool call)
     - Tool-calling turns (LLM #1 + tool + LLM #2)

## 5. Practical Optimization Opportunities

1. **Report and optimize LLM token budgets:** Prompt length and `max_completion_tokens` (`500` / `300`) directly affect generation time. Keep the system prompt concise and evaluate whether shorter responses improve perceived voice responsiveness.
2. **Avoid unnecessary second LLM calls for deterministic confirmations:** For simple `check_reservation` lookups or standard `create_reservation` success messages, a deterministic template can optionally format the reply directly, eliminating one network round trip to Groq when appropriate.
3. **Enable streaming responses:** Streaming Groq tokens (`stream=True`) over SSE or WebSockets allows the frontend to begin displaying text and queuing TTS sentence-by-sentence instead of waiting for the full response.
4. **Use async I/O and reusable HTTP clients:** Migrating to `AsyncGroq` inside an `async def` route improves concurrency under simultaneous calls.
5. **Keep SQLite optimized or migrate under load:** Enabling WAL mode or reusing a connection pool (or moving to PostgreSQL for multi-worker deployments) reduces write contention at higher traffic.
6. **Tune STT responsiveness:** Experimenting with `interimResults = true` for visual feedback or dedicated low-latency streaming STT providers can reduce perceived turn-taking delay.
7. **Pre-filter simple phrases safely:** Keeping deterministic guards (`detect_handoff`, `detect_unclear_input`) ahead of the LLM already saves an entire API call for matched requests.
