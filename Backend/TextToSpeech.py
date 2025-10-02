import pygame
import random
import asyncio
import edge_tts
import os
from dotenv import dotenv_values

# Load environment variables
env_vars = dotenv_values('.env')
AssistantVoice = env_vars.get("AssistantVoice", "en-US-AriaNeural")

# Global asyncio loop (so it doesn’t close every time)
loop = asyncio.get_event_loop()

# Async function to convert text to audio file
async def TextToAudioFile(text) -> None:
    file_path = "Data/speech.mp3"

    if os.path.exists(file_path):
        os.remove(file_path)

    communicate = edge_tts.Communicate(text, AssistantVoice, pitch='+5Hz', rate='+13%')
    await communicate.save(file_path)

# Blocking TTS function
def TTS(text, func=lambda x=None: True):
    try:
        # Run async function on persistent loop
        loop.run_until_complete(TextToAudioFile(text))

        # Initialize pygame
        pygame.mixer.init()
        pygame.mixer.music.load("Data/speech.mp3")
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            if func() is False:
                break
            pygame.time.Clock().tick(10)

        return True

    except Exception as e:
        print(f"Error in TTS: {e}")

    finally:
        try:
            func(False)
            pygame.mixer.music.stop()
            pygame.mixer.quit()
        except Exception as e:
            print(f"Cleanup error: {e}")

# Handles long text
def TextToSpeech(Text, func=lambda x=None: True):
    Data = str(Text).split('.')

    responses = [
        "The rest of the result has been printed to the chat screen, kindly check it out sir.",
        "The rest of the text is now on the chat screen, sir, please check it.",
        "You can see the rest of the text on the chat screen, sir.",
        "The remaining part of the text is now on the chat screen, sir.",
        "Sir, you'll find more text on the chat screen for you to see.",
        "The rest of the answer is now on the chat screen, sir.",
        "Sir, please look at the chat screen, the rest of the answer is there.",
        "You'll find the complete answer on the chat screen, sir.",
        "The next part of the text is on the chat screen, sir.",
        "Sir, please check the chat screen for more information."
    ]

    if len(Data) > 4 and len(Text) > 250:
        TTS(" ".join(Text.split(".")[0:2]) + ". " + random.choice(responses), func)
    else:
        TTS(Text, func)


# ---------------- MAIN ----------------
if __name__ == "__main__":
    print("🎤 Assistant Text-to-Speech Ready")
    try:
        while True:
            text = input("Enter the text: ")
            if text.strip().lower() in ["quit", "exit", "stop"]:
                print("👋 Exiting assistant...")
                break
            # TextToSpeech(text)
            TTS(text)
    finally:
        loop.close()  # close cleanly when exiting
