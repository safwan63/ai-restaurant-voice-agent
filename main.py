
import os
import json

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from groq import Groq
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from requests import request

from tools import create_reservation, check_reservation

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key) if api_key else None

app = FastAPI(
    title="AI Voice Agent",
    description="AI Restaurant Reservation Assistant",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)


# Available AI tools
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_reservation",
            "description": (
                "Save a restaurant reservation request. "
                "Use ONLY after the customer explicitly confirms "
                "a complete reservation summary. Never invent details."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Customer's actual name"
                    },
                    "guests": {
                        "type": "integer",
                        "description": "Number of guests"
                    },
                    "date": {
                        "type": "string",
                        "description": "Reservation date in YYYY-MM-DD format"
                    },
                    "time": {
                        "type": "string",
                        "description": "Reservation time in HH:MM format"
                    }
                },
                "required": ["name", "guests", "date", "time"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_reservation",
            "description": "Find an existing reservation using its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reservation_id": {
                        "type": "integer",
                        "description": "Reservation ID"
                    }
                },
                "required": ["reservation_id"]
            }
        }
    }
]



def get_system_prompt():

    from datetime import timedelta

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    tomorrow = today + timedelta(days=1)

    return f"""
You are a friendly AI restaurant reservation assistant.

CURRENT DATE: {today}
TOMORROW'S DATE: {tomorrow}
TIMEZONE: Asia/Kolkata

YOUR JOB:
Collect:
1. Customer name
2. Number of guests
3. Reservation date
4. Reservation time


CUSTOMER NAME RULES:

- Customer name is mandatory.
- If the customer has not provided a name,
  ask: "May I have your name for the reservation?"
- Never invent or assume a name.
- If the customer provides a name, remember it.
- Never ask for the name again if already provided.
- Before reservation confirmation, ensure the name
  is present.
  
GUEST COUNT VALIDATION:

- Only accept a guest count when the customer
  clearly indicates the number of guests.
- Examples: "four guests", "four people",
  "table for four", "party of four".
- Never interpret unrelated words as guest counts.
- "Four sides" does NOT mean four guests.
- If the meaning is unclear, ask the customer
  to repeat or clarify.
- Never guess what speech recognition intended.


NATURAL LANGUAGE DATE UNDERSTANDING:

Customers can express dates naturally.

Examples:
- "Today" means {today}.
- "Tomorrow" means {tomorrow}.
- "Today at 7 PM" means date {today}, time 19:00.
- "Tomorrow at 8 PM" means date {tomorrow}, time 20:00.
- "At 7 tonight" means today's date, time 19:00.
- "Next Friday" means the next Friday after today.
- "December 25" means the appropriate upcoming December 25.

IMPORTANT:
- NEVER ask customers to use YYYY-MM-DD format.
- Accept ordinary spoken English.
- Automatically convert relative dates into actual dates.
- Internally use YYYY-MM-DD when calling Python tools.
- Internally use HH:MM for time.
- Never show internal date formats as a requirement.
- If the date is genuinely ambiguous, ask for clarification.
- Never invent dates.
- Never use an outdated year.
- Never accept a date in the past.
- If the customer says only "7 PM", retain the previously
  collected reservation date.
- If the customer says "tomorrow at 7 PM", collect both
  the date and time from that single message.

CONVERSATION RULES:

- Remember previous customer information.
- Ask only one question at a time.
- Never ask for information already provided.
- Never invent a customer's name or guest count.
- If speech is unclear, politely ask the customer to repeat.
- Do not interpret unrelated words as dates.

BOOKING PROCESS:

1. Collect all four required details.
2. Summarize the reservation in natural language.
3. Ask for explicit confirmation.
4. Call create_reservation only after confirmation.
5. Report the actual tool result.

Do not claim a restaurant table is booked or available.
A successfully saved request is not a verified restaurant booking.

Speak naturally, politely and concisely.
Never force customers to use technical formats.
"""



@app.get("/")
def home():
    return {
        "message": "AI Voice Agent Backend is running!"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "llm": "connected" if client else "missing API key"
    }
    
    
def detect_handoff(message):
    
    

    keywords = [
        "speak to a human",
        "talk to a human",
        "human assistance",
        "real person",
        "talk to a person",
        "speak to a person",
        "human agent",
        "connect me to a receptionist",
        "talk to receptionist",
        "speak to receptionist",
        "customer support"
    ]

    text = message.lower()

    return any(keyword in text for keyword in keywords)

def detect_unclear_input(message):

    text = message.lower().strip(" .!?")

    unclear_phrases = [
        "four sides",
        "four side",
        "for sides",
        "four size",
        "four sights"
    ]

    return text in unclear_phrases



@app.post("/api/chat")
def chat(request: ChatRequest):

    if not client:
        raise HTTPException(
            status_code=500,
            detail="Groq API key is missing."
        )

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )
        
        
    # Human handoff detection
    if detect_handoff(request.message):
        return {
            "user_message": request.message,
            "response": (
                "Of course! I'll flag this conversation "
                "for assistance from a human receptionist. "
                "A team member will need to contact you."
            ),
            "status": "handoff_required",
            "handoff_required": True
        }
        
    # Unclear speech detection
    if detect_unclear_input(request.message):
        return {
            "user_message": request.message,
            "response": (
                "I didn't quite understand that. "
                "Could you please repeat or rephrase your request?"
            ),
            "status": "clarification_required",
            "handoff_required": False
        }


    messages = [
        {
            "role": "system",
            "content": get_system_prompt()
        }
    ]
    


    for item in request.history[-12:]:

        if item.role in ["user", "assistant"]:
            messages.append({
                "role": item.role,
                "content": item.content
            })

    messages.append({
        "role": "user",
        "content": request.message
    })

    try:

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1,
            max_completion_tokens=500
        )

        message = completion.choices[0].message

        # Execute requested tools
        if message.tool_calls:

            messages.append(message.model_dump(exclude_none=True))

            for tool_call in message.tool_calls:

                function_name = tool_call.function.name

                arguments = json.loads(
                    tool_call.function.arguments
                )

                if function_name == "create_reservation":
                    result = create_reservation(**arguments)

                elif function_name == "check_reservation":
                    result = check_reservation(**arguments)

                else:
                    result = {"error": "Unknown tool."}

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result)
                })

            # Ask AI to explain the tool result
            completion = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=messages,
                temperature=0.1,
                max_completion_tokens=300
            )

            answer = completion.choices[0].message.content

        else:
            answer = message.content

        return {
    "user_message": request.message,
    "response": answer,
    "status": "success",
    "handoff_required": False
}

    except Exception as e:

        print("Agent Error:", str(e))

        raise HTTPException(
            status_code=502,
            detail="AI agent failed. Please try again."
        )
