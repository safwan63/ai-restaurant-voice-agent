# AI Restaurant Voice Agent

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168.1-009688?logo=fastapi&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-openai%2Fgpt--oss--120b-F55036)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Web Speech API](https://img.shields.io/badge/Voice-Web%20Speech%20API%20(en--IN)-4285F4)
![Status](https://img.shields.io/badge/Stage-8%20Documented%20Prototype-success)

A voice-enabled AI restaurant reservation assistant built with **FastAPI**, **Groq LLM function calling**, **SQLite**, and a browser-based **HTML/CSS/JavaScript** interface powered by the **Web Speech API** (Speech-to-Text and Text-to-Speech).

---

## 1. Project Overview

The **AI Restaurant Voice Agent** allows customers to speak or type natural-language requests to submit a restaurant reservation request or check an existing request by ID. The backend combines deterministic pre-LLM guardrails (for human handoff and common speech-recognition errors) with Groq LLM tool calling (`openai/gpt-oss-120b`) and strict Python input validation before persisting reservation requests to a local SQLite database.

> **Important Scope Note:** This application saves reservation **requests** with status `"request_received"` in a local SQLite database (`reservations.db`). It does **not** connect to a live restaurant table-inventory system or guarantee real table availability.

---

## 2. Problem Statement

Restaurants frequently receive repetitive phone and web inquiries for table bookings, date/time clarifications, and reservation status lookups. Manual handling can create delays during peak hours, while rigid form-based interfaces force customers to enter structured dates and times.

This project explores a conversational prototype that:
- Accepts natural spoken or typed English (including relative dates such as *"today"* and *"tomorrow"*).
- Collects required booking details step by step without inventing missing information.
- Validates reservation data in Python before saving requests to SQLite.
- Recognizes explicit requests to speak with a human receptionist and flags those conversations for handoff.
- Responds both visually and audibly in the browser.

---

## 3. Key Features

- **Voice & Text Interaction:** Browser-based Speech-to-Text (`SpeechRecognition`) and Text-to-Speech (`window.speechSynthesis`) configured for `en-IN`, with a text input fallback and mute/unmute toggle.
- **Natural Language Reservation Collection:** Collects four required details — customer name, guest count, date, and time — asking one question at a time.
- **Relative Date & Time Understanding:** Uses `ZoneInfo("Asia/Kolkata")` to inject the current and next day's dates into the system prompt so phrases like *"today at 7 PM"* or *"tomorrow at 8 PM"* resolve accurately.
- **Confirmation Before Persistence:** Instructs the model to summarize all four details and wait for explicit customer confirmation before invoking `create_reservation`.
- **LLM Tool Calling:** Supports two Python tools registered via JSON schemas:
  - `create_reservation(name, guests, date, time)`
  - `check_reservation(reservation_id)`
- **Input Validation & Safety:** Validates name presence, positive integer guest counts, `YYYY-MM-DD` dates (rejecting past dates relative to `Asia/Kolkata`), and `HH:MM` time formatting in `tools.py`.
- **Pre-LLM Guardrails:** Deterministically detects human handoff keywords (`detect_handoff()`) and specific speech-recognition errors (`detect_unclear_input()`) before calling the Groq API.
- **SQLite Persistence:** Uses parameterized SQL queries in `database.py` to insert and retrieve reservation requests safely.
- **Conversation Memory Window:** Frontend maintains `conversationHistory` in memory and sends it per request; the backend forwards the last 12 `user`/`assistant` messages.
- **Automated Smoke Evaluation:** Includes `evaluation.py` (4 live endpoint checks) and `test_cases.json` (10 documented test scenarios).

---

## 4. Technology Stack

| Layer | Technology / Library | Details |
| --- | --- | --- |
| **Language** | Python 3.11 | Virtual environment created with Python `3.11.9` |
| **Backend Framework** | FastAPI `0.168.1`, Uvicorn `0.58.0` | REST API with auto-generated OpenAPI/Swagger docs |
| **Data Validation** | Pydantic `2.14.4` | Request schema validation (`ChatMessage`, `ChatRequest`) |
| **LLM Provider & Model** | Groq SDK `1.7.0` (`openai/gpt-oss-120b`) | Function/tool calling with `temperature=0.1` |
| **Database** | SQLite 3 (`sqlite3` stdlib) | Local file `reservations.db` |
| **Timezone & Env** | `zoneinfo` + `tzdata` `2026.6`, `python-dotenv` `1.2.4` | `Asia/Kolkata` date resolution and `.env` loading |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript | Dark-themed chat interface with responsive container |
| **Speech-to-Text (STT)** | Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`) | Client-side, `lang="en-IN"`, single-utterance mode |
| **Text-to-Speech (TTS)** | Web Speech API (`window.speechSynthesis`) | Client-side, `lang="en-IN"`, mute toggle |
| **Evaluation Client** | `requests` `2.34.2` | Live HTTP checks against `http://127.0.0.1:8000/api/chat` |

---

## 5. System Architecture

Source diagrams are stored in [`docs/architecture/`](docs/architecture/):
- [`system_architecture.mmd`](docs/architecture/system_architecture.mmd)
- [`reservation_workflow.mmd`](docs/architecture/reservation_workflow.mmd)
- [`tool_calling_sequence.mmd`](docs/architecture/tool_calling_sequence.mmd)

### High-Level System Architecture

```mermaid
flowchart TD
    Customer(["Customer Voice or Text Input"])

    subgraph Frontend["Frontend (Browser - HTML / CSS / JavaScript)"]
        STT["Speech-to-Text<br/>Web Speech API (en-IN)<br/>SpeechRecognition"]
        TextInput["Text Input Fallback<br/>(userInput + sendBtn)"]
        JS["Frontend Controller (script.js)<br/>Conversation History & Fetch Client"]
        TTS["Text-to-Speech<br/>window.speechSynthesis (en-IN)<br/>with Mute Toggle"]
        ChatUI["Chat UI (index.html / style.css)<br/>Message Display & Status Text"]
    end

    subgraph Backend["FastAPI Backend (main.py)"]
        API["POST /api/chat<br/>(Validates API Key & Non-Empty Message)"]
        HandoffCheck{"detect_handoff()<br/>11 Handoff Keywords"}
        UnclearCheck{"detect_unclear_input()<br/>5 Unclear Phrases"}
        PromptBuilder["System Prompt & History Window<br/>Asia/Kolkata Date Context + Last 12 Messages"]
        ToolDispatcher["Tool Dispatcher<br/>Executes create_reservation / check_reservation"]
        ResponseBuilder["JSON Response Builder<br/>status & handoff_required"]
    end

    subgraph HandoffPath["Human Handoff Detection Path"]
        HandoffResp["Flag Conversation:<br/>status = 'handoff_required'<br/>handoff_required = true<br/>(Skips LLM & Database)"]
    end

    subgraph UnclearPath["Unclear Speech Path"]
        UnclearResp["Request Clarification:<br/>status = 'clarification_required'<br/>handoff_required = false<br/>(Skips LLM & Database)"]
    end

    subgraph LLM["Groq LLM Service"]
        GroqModel["Groq Chat Completions API<br/>Model: openai/gpt-oss-120b<br/>temperature: 0.1"]
        Intent["Intent Understanding &<br/>Natural Language Date Parsing"]
        Synth["Final AI Response Generation"]
    end

    subgraph ToolsAndDB["Tools & Persistence Layer"]
        Tools["Python Tools (tools.py)<br/>create_reservation()<br/>check_reservation()"]
        DB[("SQLite Database<br/>reservations.db<br/>Table: reservations")]
    end

    AudioOut(["Customer Audio & Visual Output"])

    Customer -->|"Spoken Audio"| STT
    Customer -->|"Typed Message"| TextInput
    STT -->|"Transcript"| JS
    TextInput -->|"Text"| JS

    JS -->|"HTTP POST /api/chat<br/>{message, history}"| API

    API --> HandoffCheck
    HandoffCheck -->|"Match Found"| HandoffResp
    HandoffResp --> ResponseBuilder

    HandoffCheck -->|"No Match"| UnclearCheck
    UnclearCheck -->|"Match Found"| UnclearResp
    UnclearResp --> ResponseBuilder

    UnclearCheck -->|"Clear Input"| PromptBuilder
    PromptBuilder --> GroqModel
    GroqModel --> Intent

    Intent -->|"Tool Call Requested<br/>(tool_choice: auto)"| ToolDispatcher
    ToolDispatcher --> Tools
    Tools <-->|"save_reservation() /<br/>get_reservation()"| DB
    Tools -->|"JSON Tool Result"| Synth
    GroqModel -->|"Follow-up Call<br/>(No tools param)"| Synth

    Intent -->|"No Tool Call<br/>(Direct Reply)"| ResponseBuilder
    Synth --> ResponseBuilder

    ResponseBuilder -->|"JSON Response"| JS
    JS --> ChatUI
    JS -->|"If not muted"| TTS
    TTS -->|"Spoken Audio"| AudioOut
    ChatUI -->|"Rendered Text"| AudioOut
```

### Reservation Workflow

```mermaid
flowchart TD
    Start(["Customer Starts Conversation"]) --> Greeting["Frontend Displays Greeting:<br/>'Hello! Welcome to our restaurant.<br/>How can I help you?'"]
    Greeting --> Input["Customer Speaks (Web Speech API)<br/>or Types Message"]
    Input --> PostChat["POST /api/chat<br/>{message, history}"]

    PostChat --> KeyCheck{"GROQ_API_KEY<br/>configured?"}
    KeyCheck -- "No" --> Err500["HTTP 500:<br/>Groq API key is missing."]
    KeyCheck -- "Yes" --> EmptyCheck{"Message<br/>non-empty?"}
    EmptyCheck -- "No" --> Err400["HTTP 400:<br/>Message cannot be empty."]

    EmptyCheck -- "Yes" --> Handoff{"detect_handoff()<br/>keyword match?"}
    Handoff -- "Yes" --> HandoffOut["Return status='handoff_required'<br/>handoff_required=true"]

    Handoff -- "No" --> Unclear{"detect_unclear_input()<br/>exact phrase match?"}
    Unclear -- "Yes" --> UnclearOut["Return status='clarification_required'<br/>Ask customer to repeat or rephrase"]

    Unclear -- "No" --> BuildPrompt["Build System Prompt (Asia/Kolkata)<br/>+ Last 12 History Messages + User Message"]
    BuildPrompt --> LLMCall["Call Groq LLM (openai/gpt-oss-120b)<br/>tools=[create_reservation, check_reservation]"]

    LLMCall --> IntentType{"Customer Intent"}

    IntentType -- "Check Existing Reservation" --> CheckTool["Call check_reservation(reservation_id)"]
    CheckTool --> DBRead[("SQLite SELECT by id<br/>(reservations.db)")]
    DBRead --> FoundCheck{"Record found?"}
    FoundCheck -- "Yes" --> ReturnRecord["Return reservation dict to LLM"]
    FoundCheck -- "No" --> ReturnNotFound["Return 'Reservation not found.' to LLM"]
    ReturnRecord --> ExplainResult["Second Groq Call:<br/>Explain Tool Result in Natural Language"]
    ReturnNotFound --> ExplainResult

    IntentType -- "Create / Modify Booking Info" --> DetailsCheck{"All 4 details collected?<br/>Name, Guests, Date, Time"}
    DetailsCheck -- "No" --> AskOne["Ask One Question at a Time"]
    AskOne --> SpeakAndDisplay["Return JSON -> Display in Chat UI<br/>& Speak via Web Speech Synthesis"]

    DetailsCheck -- "Yes" --> Confirmed{"Explicit confirmation<br/>after summary?"}
    Confirmed -- "No" --> Summarize["Summarize Reservation Details<br/>& Ask for Explicit Confirmation"]
    Summarize --> SpeakAndDisplay

    Confirmed -- "Yes" --> CreateTool["Call create_reservation(name, guests, date, time)"]
    CreateTool --> Validate{"Validate name, guests >= 1,<br/>date >= today, time HH:MM"}
    Validate -- "Invalid" --> ToolErr["Return Validation Error JSON to LLM"]
    ToolErr --> ExplainResult

    Validate -- "Valid" --> DBWrite[("SQLite INSERT<br/>status = 'request_received'")]
    DBWrite --> ToolOK["Return status='success' &<br/>reservation_id to LLM"]
    ToolOK --> ExplainResult

    ExplainResult --> SpeakAndDisplay
    HandoffOut --> SpeakAndDisplay
    UnclearOut --> SpeakAndDisplay
    SpeakAndDisplay --> EndOrContinue(["Await Next Turn or End"])
    EndOrContinue --> Input
```

### AI Tool-Calling Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant Browser as Frontend (script.js)
    participant API as FastAPI Backend (main.py)
    participant Groq as Groq LLM (openai/gpt-oss-120b)
    participant Tools as Python Tools (tools.py)
    participant DB as SQLite (reservations.db)

    Customer->>Browser: Speak (en-IN) or type reservation message
    opt Voice Input
        Browser->>Browser: SpeechRecognition converts audio to transcript
    end
    Browser->>API: POST /api/chat {message, history}

    alt Human Handoff Keyword Detected
        API->>API: detect_handoff(message) -> True
        API-->>Browser: 200 OK {status: "handoff_required", handoff_required: true}
    else Unclear Speech Phrase Detected
        API->>API: detect_unclear_input(message) -> True
        API-->>Browser: 200 OK {status: "clarification_required", handoff_required: false}
    else Normal Conversation Flow
        API->>Groq: chat.completions.create(tools=TOOLS, tool_choice="auto")
        Groq-->>API: Assistant message (text or tool_calls)

        opt Tool Call Requested
            API->>Tools: create_reservation(...) or check_reservation(...)
            Tools->>DB: Parameterized SQLite INSERT or SELECT
            DB-->>Tools: reservation_id / row / None
            Tools-->>API: JSON tool result
            API->>Groq: Follow-up chat.completions.create(messages)
            Groq-->>API: Final natural-language explanation
        end

        API-->>Browser: 200 OK {user_message, response, status: "success", handoff_required: false}
    end

    Browser->>Browser: Render reply & update conversationHistory
    opt Not Muted
        Browser->>Browser: speechSynthesis.speak(utterance) [en-IN]
        Browser-->>Customer: Spoken audio response
    end
```

---

## 6. Project Folder Structure

```text
ai-restaurant-voice-agent/
├── docs/
│   ├── architecture/
│   │   ├── system_architecture.mmd
│   │   ├── reservation_workflow.mmd
│   │   └── tool_calling_sequence.mmd
│   ├── api_documentation.md
│   ├── database_schema.md
│   ├── evaluation_report.md
│   ├── failure_handling.md
│   └── latency_analysis.md
├── frontend/
│   ├── index.html          # Chat interface and voice controls
│   ├── script.js           # STT, TTS, history state, and backend API client
│   └── style.css           # Dark-theme responsive styling
├── .env.example            # Safe environment variable template
├── .gitignore              # Excludes venv, .env, caches, DB files, IDE/OS files
├── agent.py                # Empty placeholder file (0 bytes, unused)
├── database.py             # SQLite initialization, insert, and lookup functions
├── evaluation.py           # Automated 4-test evaluation script
├── main.py                 # FastAPI app, LLM orchestration, guardrails, endpoints
├── README.md               # Project documentation
├── requirements.txt        # Pinned Python dependencies
├── test_cases.json         # Catalog of 10 documented test scenarios
└── tools.py                # Reservation creation and lookup tools with validation
```

> Local-only files excluded from Git by `.gitignore`: `.env`, `reservations.db`, `venv/`, `__pycache__/`, `*.pyc`, `.DS_Store`, `.vscode/`.

---

## 7. Installation Instructions

### Prerequisites
- **Python 3.11** (recommended; matches existing virtual environment)
- A **Groq API key** from the [Groq Console](https://console.groq.com/)
- **Google Chrome** or another Chromium-based browser for Web Speech API voice input/output

### Setup Steps

1. **Clone the repository:**
   ```bash
   git clone https://github.com/safwan63/ai-restaurant-voice-agent.git
   cd ai-restaurant-voice-agent
   ```

2. **Create and activate a virtual environment:**

   On **Windows (PowerShell):**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   On **macOS / Linux:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## 8. Environment Variable Configuration

Copy `.env.example` to `.env` and add your Groq API key:

On **Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

On **macOS / Linux:**
```bash
cp .env.example .env
```

Edit `.env`:
```env
GROQ_API_KEY=your_groq_api_key_here
```

| Variable | Required | Description |
| --- | --- | --- |
| `GROQ_API_KEY` | Yes | API key used to initialize the `Groq` client in `main.py`. Without it, `GET /health` reports `"llm": "missing API key"` and `POST /api/chat` returns HTTP `500`. |

> **Security:** Never commit `.env` or hardcode API keys in source files. `.env` is excluded in `.gitignore`.

---

## 9. Backend Execution Instructions

Start the FastAPI backend from the **project root directory** (so the relative `reservations.db` path points to the project root):

```bash
uvicorn main:app --reload
```

Verify the server is running:
- Root check: `http://127.0.0.1:8000/`
- Health check: `http://127.0.0.1:8000/health`
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

`database.py` automatically runs `create_table()` on import, creating `reservations.db` and the `reservations` table if they do not already exist.

---

## 10. Frontend Execution Instructions

The frontend is static HTML/CSS/JavaScript and points to `http://127.0.0.1:8000/api/chat`.

With the backend running, either:

- **Option A (Recommended — Local HTTP Server):**
  ```bash
  cd frontend
  python -m http.server 5500
  ```
  Then open `http://127.0.0.1:5500` in Google Chrome. (Serving over `http://localhost` / `127.0.0.1` avoids microphone permission restrictions that some browsers enforce on `file://` URLs.)

- **Option B (Direct File Open):**
  Open `frontend/index.html` directly in Chrome.

Grant microphone permission when prompted, click **Start Speaking**, or type a message and click **Send**. Use **Mute Voice** / **Unmute Voice** to control spoken playback.

---

## 11. API Endpoint Documentation

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/` | Returns `{"message": "AI Voice Agent Backend is running!"}` |
| `GET` | `/health` | Returns `{"status": "healthy", "llm": "connected" \| "missing API key"}` |
| `POST` | `/api/chat` | Accepts `{ "message": "...", "history": [...] }` and returns assistant reply, `status`, and `handoff_required` |

Full request/response schemas, status codes (`200`, `400`, `422`, `500`, `502`), CORS details, and `curl` examples are documented in [`docs/api_documentation.md`](docs/api_documentation.md).

---

## 12. Database Schema

SQLite database file: `reservations.db`

```sql
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    guests INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    status TEXT NOT NULL
);
```

All inserted rows receive `status = "request_received"`. Queries in `database.py` use parameterized `?` placeholders. See [`docs/database_schema.md`](docs/database_schema.md) for column constraints, helper functions, and schema limitations.

---

## 13. AI Tool-Calling Workflow

1. `main.py` sends the system prompt (with `Asia/Kolkata` date context), up to the last `12` conversation history messages, and the current user message to Groq (`openai/gpt-oss-120b`, `temperature=0.1`, `max_completion_tokens=500`, `tool_choice="auto"`).
2. If the model responds with `tool_calls`, `main.py` parses `tool_call.function.arguments` with `json.loads()` and dispatches to:
   - `create_reservation(name, guests, date, time)` → validates inputs, inserts row into SQLite, returns `reservation_id`.
   - `check_reservation(reservation_id)` → fetches row from SQLite by `id`.
   - Any unknown tool name returns `{"error": "Unknown tool."}`.
3. Each tool result is appended as a `role: "tool"` message linked by `tool_call_id`.
4. A second Groq call (`temperature=0.1`, `max_completion_tokens=300`, without `tools`) turns the JSON tool result into a concise natural-language reply.

---

## 14. Speech-to-Text and Text-to-Speech Workflow

Both STT and TTS run **client-side** in [`frontend/script.js`](frontend/script.js) using the browser's built-in Web Speech API (no server-side audio upload or external STT/TTS API cost):

- **Speech-to-Text (`SpeechRecognition || webkitSpeechRecognition`):**
  - Configured with `lang = "en-IN"`, `continuous = false`, `interimResults = false`.
  - When a spoken utterance finishes, `onresult` extracts `event.results[0][0].transcript`, fills the input field, and calls `sendMessage(text)`.
- **Text-to-Speech (`window.speechSynthesis`):**
  - Calls `window.speechSynthesis.cancel()` first to prevent overlapping playback.
  - Creates a `SpeechSynthesisUtterance` with `lang = "en-IN"`, `rate = 1`, `pitch = 1`, and `volume = 1`.
  - Skips speech when the user toggles **Mute Voice**.

---

## 15. Evaluation Methodology

To run the live evaluation script while the backend is running on `http://127.0.0.1:8000`:

```bash
python evaluation.py
```

`evaluation.py` executes 4 single-turn HTTP checks (`history: []`, `timeout=60`) measuring:
- **Pass rate** via expected keyword presence and/or `handoff_required` boolean matching.
- **Average backend response time** via `time.perf_counter()` around each `POST /api/chat` request.
- **Handoff accuracy** across tests that define `expected_handoff`.

A broader 10-scenario catalog is maintained in [`test_cases.json`](test_cases.json), though `evaluation.py` does not currently load it dynamically.

---

## 16. Actual Evaluation Results

Latest verified run of [`evaluation.py`](evaluation.py):

| Metric | Verified Result |
| --- | --- |
| Total tests | `4` |
| Passed | `4` |
| Failed | `0` |
| Pass rate | `100%` |
| Average backend response time | `0.44` seconds |
| Handoff accuracy | `100%` (on tested cases) |

> **Scope Caveat:** These are **initial results from four single-turn tests** and are **not** production-level guarantees. Two of the four tests trigger pre-LLM short-circuit rules, so `0.44s` reflects a blend of fast deterministic responses and live Groq API calls. Individual per-test latencies are not recorded.

See [`docs/evaluation_report.md`](docs/evaluation_report.md) and [`docs/latency_analysis.md`](docs/latency_analysis.md) for the full analysis.

---

## 17. Failure Handling Mechanisms

- **Backend guardrails:** Missing `GROQ_API_KEY` (`500`), empty message (`400`), malformed payload (`422`), LLM/tool exception fallback (`502`).
- **Human handoff detection:** Checks 11 lowercase keywords in `detect_handoff()` and returns `status: "handoff_required"`, `handoff_required: true` without invoking the LLM.
- **Unclear speech detection:** Matches 5 exact normalized phrases (e.g., `"four sides"`) in `detect_unclear_input()` and asks the customer to repeat.
- **Tool validation:** Rejects empty names, guest counts `< 1` or non-integers, invalid date/time formats, and past dates (`Asia/Kolkata`).
- **Frontend protections:** Concurrent send lock (`isSending`), button disabling during requests, XSS-safe `textContent` rendering, speech error handling, and text input fallback if STT is unavailable.

See [`docs/failure_handling.md`](docs/failure_handling.md) for complete details.

---

## 18. Current Limitations

- **No real table availability engine:** Saves reservation requests as `"request_received"` only; does not verify seat capacity or prevent double-booking.
- **No duplicate-reservation constraint:** Neither `database.py` nor `tools.py` checks for duplicate rows; duplicate prevention relies solely on the system prompt.
- **Keyword-based handoff & unclear input checks:** Fixed keyword/phrase lists can miss paraphrased escalation requests or unclear speech embedded in longer sentences.
- **No live escalation workflow:** `handoff_required: true` flags the JSON response, but no receptionist alert, email, webhook, or distinct frontend UI banner is wired up.
- **Browser-dependent voice APIs:** Best supported in Chromium-based browsers (e.g., Chrome/Edge); relies on client OS voices and microphone permissions.
- **No server-side session persistence or authentication:** Conversation history lives in browser memory and clears on page reload; endpoints have no auth or rate limiting.
- **Development-only CORS & URL:** `allow_origins=["*"]` with `allow_credentials=True` in `main.py`, and `http://127.0.0.1:8000/api/chat` is hardcoded in `frontend/script.js`.
- **Minor repository artifacts:** `agent.py` is an empty unused file, and `main.py` contains unused `from requests import request` and duplicate `from datetime import timedelta` imports.
- **Small automated test suite:** `evaluation.py` runs 4 hardcoded single-turn tests and does not execute `test_cases.json` or test tool-calling/SQLite writes.
- **Uninstrumented stage latencies:** STT, individual LLM calls, tool/DB execution, and TTS latencies are not yet measured separately.

---

## 19. Future Improvements

- Load and execute all 10 scenarios from `test_cases.json`, including multi-turn conversations and SQLite state assertions.
- Add database-level duplicate-reservation prevention, timestamps (`created_at`), contact fields, and `update_reservation` / `cancel_reservation` tools.
- Integrate a real human handoff channel (webhook, email, or staff dashboard notification) and highlight handoff status in the frontend UI.
- Instrument per-stage latency (STT, LLM call #1, tool/DB execution, LLM call #2, TTS) and explore streaming responses (`stream=True`) for lower perceived latency.
- Replace rigid keyword handoff/unclear lists with structured LLM classification or broader intent detection.
- Add structured logging, automatic API retry/backoff, explicit tool-argument validation error handling, rate limiting, and restricted production CORS origins.
- Make the frontend backend API URL configurable for deployment.
- Consider PostgreSQL and server-side session storage for multi-worker production environments.
- Clean up unused `agent.py` and unused imports in `main.py` in a future code-maintenance pass.

---

## 20. Detailed Documentation

| Document | Contents |
| --- | --- |
| [`docs/api_documentation.md`](docs/api_documentation.md) | Endpoint specifications, Pydantic schemas, examples, errors, and tool JSON schemas |
| [`docs/database_schema.md`](docs/database_schema.md) | SQLite schema, constraints, access layer, and schema limitations |
| [`docs/evaluation_report.md`](docs/evaluation_report.md) | Evaluation methodology, verified results, `test_cases.json` mapping, and limitations |
| [`docs/latency_analysis.md`](docs/latency_analysis.md) | Component-by-component latency map, instrumentation gaps, and optimizations |
| [`docs/failure_handling.md`](docs/failure_handling.md) | Frontend/backend error handling, handoff/unclear phrase lists, tool validation, and gaps |

---

## 21. Author

**Safwan Hashim**  
GitHub: [https://github.com/safwan63](https://github.com/safwan63)
