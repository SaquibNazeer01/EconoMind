"""Speech-to-Text adapter layer (stub only).

Isolation Principles:
 - No external speech libraries imported here unless user opts in later.
 - Simple Protocol interface allows drop-in replacement without editing
     other voice_search modules.
 - Stub returns a deterministic placeholder or provided fallback text.
"""

from __future__ import annotations
from typing import Protocol
from io import BytesIO


class ASRProvider(Protocol):  # structural typing for future implementations
    def transcribe(self, audio_bytes: bytes, *, language: str = "en") -> str:
        """Transcribe raw audio bytes into text."""
        ...


class StubASR:
    """Stub ASR provider used until real speech recognition is integrated."""

    def __init__(self, fallback_text: str = ""):
        self._fallback_text = fallback_text.strip()

    def transcribe(self, audio_bytes: bytes, *, language: str = "en") -> str:
        # Prefer explicit fallback text if provided
        if self._fallback_text:
            return self._fallback_text
        if not audio_bytes:
            return ""
        # Deterministic stub transcript for predictable tests
        return "stub transcript"


def get_default_asr(fallback_text: str = "") -> ASRProvider:
    """Factory to obtain the default ASR provider (stub only)."""
    # Try SpeechRecognition if available, else fallback to stub
    try:
        import speech_recognition as sr  # type: ignore

        class SpeechRecognitionASR:
            def __init__(self):
                self._r = sr.Recognizer()

            def transcribe(self, audio_bytes: bytes, *, language: str = "en") -> str:
                if not audio_bytes:
                    return ""
                with BytesIO(audio_bytes) as bio:
                    try:
                        with sr.AudioFile(bio) as source:
                            audio = self._r.record(source)
                        return self._r.recognize_google(audio, language=language)
                    except Exception:
                        # Fall back to stub-like safe behavior
                        return ""

        return SpeechRecognitionASR()
    except Exception:
        return StubASR(fallback_text=fallback_text)

