"""Speech-to-text and text-to-speech providers behind one small interface, so they can be swapped.

Endpoints as documented (Dec 2026):
  Sarvam   STT  POST https://api.sarvam.ai/speech-to-text   (multipart: file, model=saaras:v4, mode, language_code)
           TTS  POST https://api.sarvam.ai/text-to-speech   (json: text, language_code, model=bulbul:v4-flash) -> audios[base64 wav]
           auth header: api-subscription-key
  Deepgram STT  POST https://api.deepgram.com/v1/listen?model=nova-3&language=multi&smart_format=true
                -> results.channels[0].alternatives[0].transcript
           TTS  POST https://api.deepgram.com/v1/speak?model=aura-2-thalia-en  (json: text) -> audio bytes
           auth header: Authorization: Token <key>
"""

import base64
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

TAMIL = re.compile(r"[\u0B80-\u0BFF]")
MIME = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aiff": "audio/aiff", ".ogg": "audio/ogg"}


@dataclass
class Transcript:
    text: str
    language: str | None = None


class STT(Protocol):
    name: str
    def transcribe(self, audio_path: Path) -> Transcript: ...


class TTS(Protocol):
    name: str
    def speak(self, text: str, language: str) -> tuple[bytes, str]: ...  # (audio bytes, file extension)


def _key(var: str) -> str:
    key = os.getenv(var)
    if not key:
        raise RuntimeError(f"{var} missing in .env")
    return key


class SarvamSTT:
    """Good default for Indian languages; mode=codemix keeps English words in Tamil-English speech."""
    name = "sarvam-saaras-v4"

    def __init__(self, mode: str = "codemix", timeout: float = 60):
        self.mode, self.timeout = mode, timeout

    def transcribe(self, audio_path: Path) -> Transcript:
        with open(audio_path, "rb") as f:
            r = httpx.post("https://api.sarvam.ai/speech-to-text", timeout=self.timeout,
                           headers={"api-subscription-key": _key("SARVAM_API_KEY")},
                           files={"file": (audio_path.name, f, MIME.get(audio_path.suffix.lower(), "audio/wav"))},
                           data={"model": "saaras:v4", "mode": self.mode, "language_code": "unknown"})
        r.raise_for_status()
        j = r.json()
        return Transcript(j.get("transcript", ""), j.get("language_code"))


class DeepgramSTT:
    name = "deepgram-nova-3"

    def transcribe(self, audio_path: Path) -> Transcript:
        r = httpx.post("https://api.deepgram.com/v1/listen", timeout=60,
                       params={"model": "nova-3", "language": "multi", "smart_format": "true"},
                       headers={"Authorization": f"Token {_key('DEEPGRAM_API_KEY')}",
                                "Content-Type": MIME.get(audio_path.suffix.lower(), "audio/wav")},
                       content=audio_path.read_bytes())
        r.raise_for_status()
        alt = r.json()["results"]["channels"][0]["alternatives"][0]
        return Transcript(alt.get("transcript", ""), r.json()["results"]["channels"][0].get("detected_language"))


class SarvamTTS:
    name = "sarvam-bulbul-v4-flash"

    def speak(self, text: str, language: str) -> tuple[bytes, str]:
        r = httpx.post("https://api.sarvam.ai/text-to-speech", timeout=60,
                       headers={"api-subscription-key": _key("SARVAM_API_KEY")},
                       json={"text": text[:2500], "language_code": language, "model": "bulbul:v4-flash"})
        r.raise_for_status()
        return base64.b64decode(r.json()["audios"][0]), ".wav"


class DeepgramTTS:
    """English only."""
    name = "deepgram-aura-2"

    def speak(self, text: str, language: str) -> tuple[bytes, str]:
        r = httpx.post("https://api.deepgram.com/v1/speak", timeout=60, params={"model": "aura-2-thalia-en"},
                       headers={"Authorization": f"Token {_key('DEEPGRAM_API_KEY')}"}, json={"text": text})
        r.raise_for_status()
        return r.content, ".mp3"


def answer_language(text: str) -> str:
    """Reply in Tamil if the answer contains Tamil script, otherwise Indian English."""
    return "ta-IN" if TAMIL.search(text) else "en-IN"


def make_stt(name: str | None = None) -> STT:
    name = name or os.getenv("STT_PROVIDER", "sarvam")
    return {"sarvam": SarvamSTT, "deepgram": DeepgramSTT}[name]()


def make_tts(name: str | None = None) -> TTS:
    name = name or os.getenv("TTS_PROVIDER", "sarvam")
    return {"sarvam": SarvamTTS, "deepgram": DeepgramTTS}[name]()
