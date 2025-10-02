"""
Chatbot.py
Improved, safer, and Groq-compatible chatbot wrapper.

Key improvements:
 - Uses a current recommended Groq model by default (llama-3.3-70b-versatile)
 - Uses max_completion_tokens instead of deprecated max_tokens
 - Safer environment handling (no full env dumps, masked debug prints)
 - Robust streaming parsing and non-stream fallback
 - Does NOT erase chat log on arbitrary errors (backups corrupted logs)
 - Allows overriding model and streaming via environment variables
"""

from groq import Groq
import datetime
from dotenv import load_dotenv
import os
from pathlib import Path
from json import load, dump, JSONDecodeError
import shutil
import sys
from typing import Optional

# -------------------------
# Paths and dotenv loading
# -------------------------
root_dir = Path(__file__).resolve().parent.parent  # project root
env_path = root_dir / ".env"
if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    # still allow env from real environment
    load_dotenv()

# -------------------------
# Helpers
# -------------------------
def mask_key(k: Optional[str]) -> str:
    if not k:
        return "<missing>"
    s = str(k)
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"

def first_env(*names):
    for n in names:
        v = os.getenv(n)
        if v:
            return v
    return None

# -------------------------
# Read environment config
# -------------------------
USER_NAME = os.getenv("USER_NAME")
Assistantname = first_env("Assistantname", "ASSISTANTNAME", "ASSISTANT_NAME") or "Assistant"

# Groq API key: accept several common variants; prefer GROQ_API_KEY
GroqAPIKey = first_env("GROQ_API_KEY", "GROQAPIKEY", "GroqAPIKey", "GROQ_KEY")
# Model override (optional)
MODEL_NAME = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Streaming enabled? (default True)
STREAMING = os.getenv("GROQ_STREAM", "1") not in ("0", "false", "False")

# Minimal debug/visibility (avoid printing secrets)
print(f"Using .env at: {env_path}")
print(f"Username: {USER_NAME}")
print(f"Assistantname: {Assistantname}")
print(f"Groq API key presence (masked): {mask_key(GroqAPIKey)}")
print(f"Model: {MODEL_NAME}")
print(f"Streaming: {STREAMING}")

if not GroqAPIKey:
    raise ValueError(
        "Groq API key not found. Set GROQ_API_KEY in your .env or environment variables."
    )

# -------------------------
# Initialize Groq client
# -------------------------
client = Groq(api_key=GroqAPIKey)

# -------------------------
# System / default messages
# -------------------------
System = f"""Hello, I am {USER_NAME}. You are a very accurate and advanced AI chatbot named {Assistantname}.
*** Do not tell time until I ask, do not talk too much, just answer the question.***
*** Reply in only English, even if the question is in Hindi, reply in English.***
*** Do not provide notes in the output, just answer the question and never mention your training data. ***
"""

SystemChatBot = [{"role": "system", "content": System}]

# -------------------------
# Chatlog setup
# -------------------------
data_dir = root_dir / "Data"
data_dir.mkdir(parents=True, exist_ok=True)
chatlog_path = data_dir / "Chatlog.json"

# Load existing chat log safely
messages = []
if chatlog_path.exists():
    try:
        with open(chatlog_path, "r", encoding="utf-8") as f:
            messages = load(f)
            if not isinstance(messages, list):
                raise JSONDecodeError("chat log root is not a list", doc=str(type(messages)), pos=0)
    except JSONDecodeError:
        # Backup the corrupted log and start fresh
        backup_path = chatlog_path.with_suffix(".corrupt.json")
        shutil.copy(chatlog_path, backup_path)
        print(f"Warning: Chat log corrupted. Backed up to {backup_path}. Starting a new chat log.")
        messages = []
        with open(chatlog_path, "w", encoding="utf-8") as f:
            dump([], f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Warning: couldn't read chat log: {e}. Continuing with empty history.")
        messages = []
else:
    messages = []
    with open(chatlog_path, "w", encoding="utf-8") as f:
        dump([], f, indent=4, ensure_ascii=False)

# -------------------------
# Utilities
# -------------------------
def RealtimeInformation() -> str:
    now = datetime.datetime.now()
    return (
        "Please use this real-time information if needed.\n"
        f"Day: {now.strftime('%A')}\n"
        f"Date: {now.strftime('%d')}\n"
        f"Month: {now.strftime('%B')}\n"
        f"Year: {now.strftime('%Y')}\n"
        f"Time: {now.strftime('%H')} hours {now.strftime('%M')} minutes {now.strftime('%S')} seconds.\n"
    )

def AnswerModifier(answer: str) -> str:
    # Remove repeated blank lines and trim
    lines = answer.splitlines()
    non_empty = [ln.rstrip() for ln in lines if ln.strip()]
    return "\n".join(non_empty).strip()

# -------------------------
# Chatbot main
# -------------------------
def Chatbot(Query: str) -> str:
    """
    Send query to Groq chat completion and return assistant reply (string).
    Uses streaming if configured; fallback to non-streamed response if needed.
    """
    global messages

    try:
        # Refresh messages from disk (best-effort) so multiple process runs remain consistent
        try:
            if chatlog_path.exists():
                with open(chatlog_path, "r", encoding="utf-8") as f:
                    disk_messages = load(f)
                    if isinstance(disk_messages, list):
                        messages = disk_messages
        except Exception:
            # ignore disk read errors here; proceed with in-memory messages
            pass

        # Append user message
        messages.append({"role": "user", "content": Query})

        # Build request messages: system instruction, realtime system, then last N turns for context
        request_messages = SystemChatBot + [{"role": "system", "content": RealtimeInformation()}] + messages[-10:]

        model = MODEL_NAME

        # Use max_completion_tokens (recommended) rather than max_tokens
        max_completion_tokens = 1024

        Answer = ""

        if STREAMING:
            # streaming path (robust parsing)
            try:
                stream = client.chat.completions.create(
                    model=model,
                    messages=request_messages,
                    temperature=0.7,
                    top_p=1,
                    stream=True,
                    max_completion_tokens=max_completion_tokens,
                )

                for chunk in stream:
                    # chunk is a Pydantic model; be tolerant:
                    try:
                        # most streaming examples expose chunk.choices[0].delta.content
                        delta = chunk.choices[0].delta
                        content = getattr(delta, "content", None)
                        if content:
                            Answer += content
                    except Exception:
                        # fallback: sometimes the chunk may include a finished message
                        try:
                            content = chunk.choices[0].message.content
                            if content:
                                Answer += content
                        except Exception:
                            # ignore noise chunks
                            pass

                # If streaming yielded nothing (edge-case), try non-stream single-call fallback
                if not Answer:
                    completion = client.chat.completions.create(
                        model=model,
                        messages=request_messages,
                        temperature=0.7,
                        top_p=1,
                        stream=False,
                        max_completion_tokens=max_completion_tokens,
                    )
                    Answer = completion.choices[0].message.content or ""
            except Exception as e:
                # If streaming failed for some reason, fallback to non-stream
                print(f"Streaming failed, falling back to non-stream. Error: {e}")
                completion = client.chat.completions.create(
                    model=model,
                    messages=request_messages,
                    temperature=0.7,
                    top_p=1,
                    stream=False,
                    max_completion_tokens=max_completion_tokens,
                )
                Answer = completion.choices[0].message.content or ""
        else:
            # Non-stream path
            completion = client.chat.completions.create(
                model=model,
                messages=request_messages,
                temperature=0.7,
                top_p=1,
                stream=False,
                max_completion_tokens=max_completion_tokens,
            )
            Answer = completion.choices[0].message.content or ""

        # Clean tokens like '</s>' if present and format the answer
        Answer = Answer.replace("</s>", "")
        Answer = AnswerModifier(Answer)

        # Append assistant message to history and persist (keep last 20)
        messages.append({"role": "assistant", "content": Answer})
        try:
            with open(chatlog_path, "w", encoding="utf-8") as f:
                dump(messages[-20:], f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: failed to write chat log: {e}")

        return Answer

    except Exception as e:
        # Do NOT erase the chat log automatically. Report the error clearly (mask details).
        err_str = str(e)
        print(f"Error while calling Groq API: {err_str}")
        return f"Sorry, I encountered an error while contacting the model. Error: {err_str}"

# -------------------------
# CLI entrypoint
# -------------------------
if __name__ == "__main__":
    print("Chatbot started. Type your message and press enter. Type exit/quit/bye to end.")
    try:
        while True:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "bye"):
                print("Goodbye!")
                break
            response = Chatbot(user_input)
            print(f"Bot: {response}\n")
    except KeyboardInterrupt:
        print("\nInterrupted. Bye!")
        sys.exit(0)
