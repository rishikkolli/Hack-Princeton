"""Input/output backends: plain text (default) and microphone + text-to-speech."""

from __future__ import annotations

from typing import Callable, Optional


class TextIO:
    """Keyboard input and printed output. Needs no extra packages."""

    def __init__(self, read: Optional[Callable[[str], str]] = None,
                 write: Optional[Callable[[str], None]] = None):
        self._read = read or (lambda prompt: input(prompt))
        self._write = write or print

    def say(self, text: str) -> None:
        self._write(f"Aurora: {text}")

    def show(self, text: str) -> None:
        self._write(text)

    def listen(self) -> Optional[str]:
        try:
            return self._read("You: ")
        except EOFError:
            return None


class VoiceIO:
    """Speaks prompts with pyttsx3 and listens with SpeechRecognition (Google Web Speech)."""

    def __init__(self, phrase_time_limit: float = 15.0, rate: int = 160):
        try:
            import pyttsx3
            import speech_recognition as sr
        except ImportError as exc:  # pragma: no cover - depends on optional packages
            raise SystemExit(
                "Voice mode needs extra packages: pip install -r requirements-voice.txt"
            ) from exc
        self._sr = sr
        self._recognizer = sr.Recognizer()
        self._phrase_time_limit = phrase_time_limit
        self._tts = pyttsx3.init()
        self._tts.setProperty("rate", rate)
        voices = self._tts.getProperty("voices") or []
        female = [v for v in voices if "female" in (getattr(v, "gender", "") or "").lower()
                  or "zira" in v.name.lower() or "samantha" in v.name.lower()]
        if female:
            self._tts.setProperty("voice", female[0].id)

    def say(self, text: str) -> None:
        print(f"Aurora: {text}")
        self._tts.say(text)
        self._tts.runAndWait()

    def show(self, text: str) -> None:
        print(text)

    def listen(self) -> Optional[str]:
        sr = self._sr
        try:
            with sr.Microphone() as mic:
                self._recognizer.adjust_for_ambient_noise(mic, duration=0.3)
                audio = self._recognizer.listen(mic, timeout=8, phrase_time_limit=self._phrase_time_limit)
            text = self._recognizer.recognize_google(audio)
        except (sr.WaitTimeoutError, sr.UnknownValueError):
            return None
        except sr.RequestError as exc:
            print(f"(Speech service unavailable: {exc}. Type your answer instead.)")
            try:
                return input("You: ")
            except EOFError:
                return None
        print(f"You: {text}")
        return text
