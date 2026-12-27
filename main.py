import speech_recognition as sr
import pygame
import edge_tts
import asyncio
import tempfile
import os
import sys
import time

from pathlib import Path
from google import genai
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError(
        "GEMINI_API_KEY not found. Add it to your .env file."
    )


client = genai.Client(api_key=api_key)

chat = client.chats.create(
    model="gemini-3.5-flash-lite",
    config={
        "system_instruction": """
        You are Jarvis, a personal AI voice assistant.
        Never describe yourself as ChatGPT or a text-based AI.
        Respond naturally and conversationally.
        Keep answers concise because your responses are spoken aloud.
        Maintain conversation context and understand follow-up questions.
        """
    }
)


recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True
recognizer.pause_threshold = 0.7
recognizer.non_speaking_duration = 0.5

pygame.mixer.init()


async def generate_speech(text, filename):

    for attempt in range(3):

        try:
            communicate = edge_tts.Communicate(
                text,
                voice="en-US-GuyNeural"
            )

            await asyncio.wait_for(
                communicate.save(filename),
                timeout=30
            )

            if os.path.exists(filename) and os.path.getsize(filename) > 0:
                return True

        except Exception as e:
            print(f"Voice attempt {attempt + 1} failed:", repr(e))

            await asyncio.sleep(2)

    return False
def speak(text):

    if not text:
        return

    print("\nJarvis:", text)

    filename = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".mp3",
            delete=False
        ) as file:
            filename = file.name

        print("Generating voice...")

        asyncio.run(generate_speech(text, filename))

        if not os.path.exists(filename) or os.path.getsize(filename) == 0:
            raise RuntimeError("Audio generation failed.")

        pygame.mixer.music.load(filename)
        pygame.mixer.music.play()

        print("Speaking...")

        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(20)

        pygame.mixer.music.unload()

        print("Speech completed.")

    except Exception as e:
        print("Voice Error:", repr(e))

    finally:
        if filename:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
            except pygame.error:
                pass

            try:
                os.remove(filename)
            except OSError:
                pass


def listen():

    try:
        with sr.Microphone() as source:

            print("\nListening...")

            audio = recognizer.listen(
                source,
                timeout=5,
                phrase_time_limit=12
            )

        print("Recognizing...")

        command = recognizer.recognize_google(
            audio,
            language="en-IN"
        )

        print("You:", command)

        return command.lower()

    except sr.WaitTimeoutError:
        print("No speech detected.")
        return ""

    except sr.UnknownValueError:
        print("Could not understand.")
        return ""

    except sr.RequestError as e:
        print("Speech Recognition Error:", e)
        return ""

    except Exception as e:
        print("Microphone Error:", repr(e))
        return ""


def ai_response(command):

    try:
        print("\nJarvis is thinking...")

        response = chat.send_message(command)

        answer = response.text

        if answer:
            speak(answer)
        else:
            speak("Sorry, I could not generate an answer.")

    except Exception as e:
        print("Gemini Error:", repr(e))
        speak("Sorry, something went wrong.")


def main():

    try:
        with sr.Microphone() as source:
            print("Calibrating microphone...")
            recognizer.adjust_for_ambient_noise(
                source,
                duration=1
            )

        speak("Hello! I am Jarvis. What would you like to talk about?")

        while True:

            command = listen()

            if not command:
                continue

            if any(phrase in command for phrase in [
                "stop jarvis",
                "exit jarvis",
                "quit jarvis",
                "goodbye jarvis"
            ]):
                speak("Goodbye! Have a nice day.")
                break

            ai_response(command)

    except KeyboardInterrupt:
        print("\nJarvis stopped.")

    except Exception as e:
        print("Application Error:", repr(e))

    finally:
        pygame.mixer.quit()


if __name__ == "__main__":
    main()