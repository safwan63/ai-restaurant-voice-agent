
const micBtn = document.getElementById("micBtn");
const sendBtn = document.getElementById("sendBtn");
const userInput = document.getElementById("userInput");
const chatBox = document.getElementById("chatBox");
const statusText = document.getElementById("status");

const muteBtn = document.getElementById("muteBtn");

let isMuted = false;
let currentUtterance = null;

const SpeechRecognition =
    window.SpeechRecognition ||
    window.webkitSpeechRecognition;

let recognition;
let isSending = false;

// Store conversation history
let conversationHistory = [];

if (SpeechRecognition) {
    recognition = new SpeechRecognition();

    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onstart = () => {
        statusText.innerText = "Listening...";
        micBtn.innerText = "Listening...";
        micBtn.disabled = true;
    };

    recognition.onresult = (event) => {
        const text = event.results[0][0].transcript;
        userInput.value = text;
        sendMessage(text);
    };

    recognition.onerror = (event) => {
        statusText.innerText = "Speech error: " + event.error;
    };

    recognition.onend = () => {
        micBtn.innerText = "🎤 Start Speaking";
        micBtn.disabled = false;
    };

} else {
    statusText.innerText =
        "Speech recognition is not supported. Use Chrome.";
}

micBtn.addEventListener("click", () => {
    if (recognition && !isSending) {
        recognition.start();
    }
});

sendBtn.addEventListener("click", () => {
    const message = userInput.value.trim();

    if (message) {
        sendMessage(message);
    }
});

userInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
        sendBtn.click();
    }
});

async function sendMessage(message) {

    if (isSending) return;

    isSending = true;
    sendBtn.disabled = true;
    micBtn.disabled = true;

    addMessage(message, "user");
    userInput.value = "";

    statusText.innerText = "AI is thinking...";

    try {
        const response = await fetch(
            "http://127.0.0.1:8000/api/chat",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    message: message,
                    history: conversationHistory
                })
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Request failed");
        }

        addMessage(data.response, "bot");
        speakResponse(data.response);

        // Save both sides of the conversation
        conversationHistory.push(
            { role: "user", content: message },
            { role: "assistant", content: data.response }
        );

        statusText.innerText = "Ready";

    } catch (error) {
        statusText.innerText = "Error: " + error.message;
        console.error(error);
    } finally {
        isSending = false;
        sendBtn.disabled = false;
        micBtn.disabled = false;
    }
}

function addMessage(text, sender) {

    const message = document.createElement("div");

    message.className = "message " + sender;
    message.textContent = text;

    chatBox.appendChild(message);
    chatBox.scrollTop = chatBox.scrollHeight;
}

function speakResponse(text) {

    // Stop previous speech
    window.speechSynthesis.cancel();

    if (isMuted) return;

    const utterance = new SpeechSynthesisUtterance(text);

    // Voice settings
    utterance.lang = "en-IN";
    utterance.rate = 1;
    utterance.pitch = 1;
    utterance.volume = 1;

    currentUtterance = utterance;

    utterance.onstart = () => {
        statusText.innerText = "🔊 AI is speaking...";
    };

    utterance.onend = () => {
        statusText.innerText = "Ready";
        currentUtterance = null;
    };

    utterance.onerror = (event) => {
        console.error("Speech error:", event.error);
        statusText.innerText = "Speech playback failed.";
        currentUtterance = null;
    };

    window.speechSynthesis.speak(utterance);
}

muteBtn.addEventListener("click", () => {

    isMuted = !isMuted;

    if (isMuted) {
        window.speechSynthesis.cancel();
        muteBtn.innerText = "🔇 Unmute Voice";
    } else {
        muteBtn.innerText = "🔊 Mute Voice";
    }
});


