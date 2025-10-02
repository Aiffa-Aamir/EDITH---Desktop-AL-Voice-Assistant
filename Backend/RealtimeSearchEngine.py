from googlesearch import search
from groq import Groq
import datetime
from dotenv import load_dotenv
import os
from pathlib import Path
from json import load, dump, JSONDecodeError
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

# Ensure Data directory exists
data_dir = root_dir / "Data"
data_dir.mkdir(exist_ok=True)
chat_log_path = data_dir / "ChatLog.json"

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
SERP_API = os.getenv("SERP_API")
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

# Define the system instructions for the chatbot.
System = f"""Hello, I am {USER_NAME}, You are a very accurate and advanced AI chatbot named {Assistantname} which has real-time up-to-date information from the internet.
*** Provide Answers In a Professional Way, make sure to add full stops, commas, question marks, and use proper grammar.***
*** Just answer the question from the provided data in a professional way. ***"""

# Try to load the chat log from a JSON file, or create an empty one if it doesn't exist.
try:
    with open(chat_log_path, "r") as f:
        messages = load(f)
except (FileNotFoundError, JSONDecodeError):
    messages = []
    with open(chat_log_path, "w") as f:
        dump(messages, f, indent=4)

# Function to perform a Google search and format the results.
def GoogleSearch(query):
    try:
        # Option 1: Use SerpAPI (requires API key)
        # You'll need to sign up for https://serpapi.com/ (free tier available)
        import serpapi
        
        params = {
            "q": query,
            "api_key": SERP_API,  # Add to your .env
            "engine": "google"
        }
        
        search = serpapi.search(params)
        results = search.get("organic_results", [])
        
        if not results:
            return "No search results found."
        
        formatted_results = ["Web Search Results:"]
        for i, result in enumerate(results[:5], 1):
            formatted_results.append(f"\n{i}. {result.get('title', 'No title')}")
            formatted_results.append(f"   URL: {result.get('link', 'No URL')}")
            if result.get('snippet'):
                formatted_results.append(f"   Description: {result.get('snippet')}")
        
        return "\n".join(formatted_results)
        
    except Exception as e:
        # Fallback to simple message
        return f"Could not perform web search. Error: {str(e)}"

# Function to clean up the answer by removing empty lines
def answerModifier(answer):
    lines = answer.split('\n')
    non_empty_lines = [line for line in lines if line.strip()]
    modified_answer = '\n'.join(non_empty_lines)
    return modified_answer

# Predefined conversation system message and an initial user message.
SystemChatBot = [
    {'role': 'system', 'content': System},
    {'role': 'user', 'content': 'Hi'},
    {'role': 'assistant', 'content': 'Hello, how can I help you?'}
]

# Function to get real-time information like the current date and time.
def Information():
    data = ""
    current_date_time = datetime.datetime.now()
    day = current_date_time.strftime("%A")
    date = current_date_time.strftime("%d")
    month = current_date_time.strftime("%B")
    year = current_date_time.strftime("%Y")
    hour = current_date_time.strftime("%H")
    minute = current_date_time.strftime("%M")
    second = current_date_time.strftime("%S")
    data += f"Day: {day}\n"
    data += f"Date: {date}\n"
    data += f"Month: {month}\n"
    data += f"Year: {year}\n"
    data += f"Time: {hour} hours, {minute} minutes, {second} seconds.\n"
    return data

# Function to handle real-time search and response generation.
def RealtimeSearchEngine(prompt):
    global messages

    # Load the chat log from the JSON file.
    try:
        with open(chat_log_path, "r") as f:
            messages = load(f)
    except (FileNotFoundError, JSONDecodeError):
        messages = []
    
    # Perform Google search and format it properly
    search_results = GoogleSearch(prompt)
    
    # Create a temporary messages list that includes search results
    temp_messages = [
        {"role": "system", "content": System},
        {"role": "system", "content": f"Current date and time: {Information()}"},
        {"role": "system", "content": f"Web search results for '{prompt}':\n{search_results}"},
        *messages,  # Include conversation history
        {"role": "user", "content": prompt}
    ]
    
    # Generate a response using the Groq client.
    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=temp_messages,
        temperature=0.7,
        max_tokens=2048,
        top_p=1,
        stream=STREAMING,
        stop=None
    )

    Answer = ""  
    if STREAMING:
        # Concatenate response chunks from the streaming output
        for chunk in completion:  
            if chunk.choices[0].delta.content:  
                Answer += chunk.choices[0].delta.content  
    else:
        # Handle non-streaming response
        Answer = completion.choices[0].message.content

    # Clean up the response.  
    Answer = Answer.strip().replace("</s>", "") 
    
    # Update conversation history
    messages.append({"role": "user", "content": prompt})
    messages.append({"role": "assistant", "content": Answer})  

    # Save the updated chat log back to the JSON file.  
    with open(chat_log_path, "w") as f:  
        dump(messages, f, indent=4)  
    
    return answerModifier(Answer)

# Main entry point of the program
if __name__ == "__main__":  # Fixed: use == not =
    # print(GoogleSearch("weather in Rawalpindi today"))
    # print(RealtimeSearchEngine("weather in Rawalpindi today"))
    try:
        while True:
            prompt = input("ENTER YOUR QUERY: ")
            if prompt.lower() in ['exit', 'quit', 'bye']:
                print("Goodbye!")
                break
            response = RealtimeSearchEngine(prompt)
            print(f"Assistant: {response}")
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except Exception as e:
        print(f"Error: {e}")