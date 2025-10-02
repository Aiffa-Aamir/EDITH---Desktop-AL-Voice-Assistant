"""
Backend/SpeechToText.py

Provides a blocking SpeechRecognition() function used by main.py:
    Query = SpeechRecognition()

- Reads InputLanguage from .env (if present)
- Uses speech_recognition library (Google recognizer by default)
- Falls back to pocketsphinx if available
- Adjusts for ambient noise and uses sensible timeouts/limits
- Translates non-English results to English (mtranslate), if configured
- Returns a cleaned, punctuated string or None
"""

import os
import time
import logging
import traceback

# Optional: dotenv (if installed) -> graceful fallback if not present
try:
    from dotenv import dotenv_values
except Exception:
    dotenv_values = None

# speech recognition & translator
try:
    import speech_recognition as sr
except Exception as e:
    raise ImportError("speech_recognition library is required. Install via: pip install SpeechRecognition") from e

# mtranslate is optional; if missing we simply won't translate
try:
    import mtranslate as mt
except Exception:
    mt = None

# Logging setup
logger = logging.getLogger("SpeechToText")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("[SpeechToText] %(levelname)s: %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


def _load_env(path=None):
    """Load .env-like key=value pairs into a dict. Uses python-dotenv if available, otherwise simple parser."""
    env = {}
    p = path or os.path.join(os.getcwd(), ".env")
    try:
        if dotenv_values:
            env = dict(dotenv_values(p))
        else:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as fh:
                    for raw in fh:
                        line = raw.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            k, v = line.split("=", 1)
                            env[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        logger.debug("Could not load .env: %s", traceback.format_exc())
    return env


def CorrectMyQuery(query: str) -> str:
    """Format query with punctuation and capitalization."""
    if not query:
        return query
    new_query = query.strip()
    # basic heuristics for questions vs statements
    lower = new_query.lower()
    question_words = (
        "how", "what", "who", "where", "when", "why",
        "which", "whose", "whom", "can you", "could you", "would you",
    )
    ends = new_query[-1]
    if any(w in lower.split()[:3] for w in question_words) or any(w in lower for w in question_words):
        if ends not in "?!.": new_query += "?"
    else:
        if ends not in "?!.": new_query += "."
    # Capitalize first character
    return new_query[0].upper() + new_query[1:]


def UniversalTranslator(text: str) -> str:
    """Translate text to English using mtranslate if available, otherwise return original text."""
    if not text:
        return text
    if mt is None:
        return text
    try:
        translated = mt.translate(text, "en", "auto")
        return translated.capitalize()
    except Exception:
        logger.debug("Translation failed: %s", traceback.format_exc())
        return text


def SpeechRecognition(timeout: float = 6.0,
                      phrase_time_limit: float = 12.0,
                      input_language: str = None,
                      prefer_sphinx: bool = False) -> str:
    """
    Blocking call that listens to the default microphone and returns the recognized text string, or None.

    Parameters:
      - timeout: how many seconds to wait for phrase to start before giving up
      - phrase_time_limit: max seconds to record once phrase starts
      - input_language: BCP-47 language string like 'en-US' (if None, read from .env or default to 'en-US')
      - prefer_sphinx: if True, attempt pocketsphinx first (useful for offline setups)

    Returns:
      - recognized and formatted string on success, or None on failure / timeout.
    """
    env = _load_env()
    lang = input_language or env.get("InputLanguage") or env.get("INPUT_LANGUAGE") or "en-US"
    logger.info("Listening (language=%s) ...", lang)

    recognizer = sr.Recognizer()
    # recognizer.pause_threshold = 0.4
    # recognizer.energy_threshold = 200


    # Use the default microphone (you can adjust device_index via .env if you want)
    try:
        mic_kwargs = {}
        mic_index = env.get("MicrophoneIndex") or env.get("MIC_INDEX")
        if mic_index is not None:
            try:
                mic_kwargs["device_index"] = int(mic_index)
            except Exception:
                logger.debug("Invalid MicrophoneIndex in .env: %r", mic_index)
        with sr.Microphone(**mic_kwargs) as source:
            # Warm up the microphone for ambient noise calibration
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.7)
            except Exception:
                # Some platforms may fail, but it's safe to continue
                logger.debug("adjust_for_ambient_noise failed: %s", traceback.format_exc())

            # Wait/listen (blocking)
            try:
                audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
                #audio = recognizer.listen(source, timeout=3, phrase_time_limit=4)

            except sr.WaitTimeoutError:
                logger.info("No speech detected (timeout).")
                return None
            except Exception:
                logger.warning("Microphone listening failed: %s", traceback.format_exc())
                return None
    except OSError as e:
        logger.error("Could not open microphone: %s", e)
        return None

    # Try recognition
    recognized_text = None
    # prefer pocketsphinx offline if requested
    if prefer_sphinx:
        try:
            recognized_text = recognizer.recognize_sphinx(audio, language=lang)
            logger.info("Recognized (pocketsphinx): %s", recognized_text)
        except Exception:
            logger.debug("PocketSphinx failed, will try Google: %s", traceback.format_exc())

    if recognized_text is None:
        try:
            # default: Google Web Speech API (no key required for basic use)
            recognized_text = recognizer.recognize_google(audio, language=lang)
            logger.info("Recognized (google): %s", recognized_text)
        except sr.UnknownValueError:
            logger.info("Speech not understood by recognizer.")
            return None
        except sr.RequestError as e:
            logger.warning("Google speech API request error: %s", e)
            # try pocketsphinx as a fallback
            try:
                recognized_text = recognizer.recognize_sphinx(audio, language=lang)
                logger.info("Recognized (pocketsphinx fallback): %s", recognized_text)
            except Exception:
                logger.debug("PocketSphinx fallback failed: %s", traceback.format_exc())
                return None
        except Exception:
            logger.debug("Recognizer error: %s", traceback.format_exc())
            return None

    # If non-english language, translate to English (so downstream logic can assume english)
    if recognized_text and 'en' not in lang.lower():
        try:
            recognized_text = UniversalTranslator(recognized_text)
        except Exception:
            logger.debug("Translation step failed.")

    # Clean & punctuate
    try:
        recognized_text = CorrectMyQuery(recognized_text)
    except Exception:
        pass

    return recognized_text


# quick test when run standalone
if __name__ == "__main__":
    print("Running quick speech test (press Ctrl+C to stop).")
    try:
        while True:
            txt = SpeechRecognition()
            print("->", txt)
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("Exiting.")

