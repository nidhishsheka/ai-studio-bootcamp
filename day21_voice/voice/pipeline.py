"""Day 21: one voice turn = audio in -> STT -> grounded answer (Day 10 RAG) -> TTS -> audio out,
with the time of every stage measured. Latency budget for a phone-style assistant: aim for under
~2.5 s from the end of speech to the first audio."""

import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from voice.providers import STT, TTS, answer_language

CITE = re.compile(r"\s*\[\d+\]")
SPOKEN_NAMES = {"aerovent": "AeroVent V300", "flowsure": "FlowSure P20", "vitalview": "VitalView M8"}


def for_speech(answer: str, sources: list) -> str:
    """Citation markers are for screens. Say the source once at the end instead of reading '[1]' aloud."""
    text = CITE.sub("", answer).strip()
    if sources:
        s = sources[0]
        name = SPOKEN_NAMES.get(s.source.split("_")[0], s.source.split("_")[0])
        text += f" Source: {name} manual, page {s.page}."
    return text


@dataclass
class Turn:
    clip: str
    transcript: str = ""
    stt_language: str | None = None
    answer: str = ""
    status: str = ""
    tts_language: str = ""
    out_audio: str | None = None
    ms: dict = field(default_factory=dict)   # stage -> milliseconds

    @property
    def total_ms(self) -> float:
        return round(sum(self.ms.values()), 1)


class VoicePipeline:
    def __init__(self, stt: STT, rag, tts: TTS, out_dir: Path):
        self.stt, self.rag, self.tts, self.out_dir = stt, rag, tts, out_dir

    def _timed(self, turn: Turn, stage: str, fn, *args):
        start = time.perf_counter()
        try:
            return fn(*args)
        finally:
            turn.ms[stage] = round((time.perf_counter() - start) * 1000, 1)

    def run(self, audio_path: Path) -> Turn:
        turn = Turn(clip=audio_path.name)
        tr = self._timed(turn, "stt", self.stt.transcribe, audio_path)
        turn.transcript, turn.stt_language = tr.text, tr.language
        if not tr.text.strip():
            turn.status, turn.answer = "no_speech", "Sorry, I didn't catch that. Please say it again."
        else:
            res = self._timed(turn, "llm", self.rag.answer, tr.text)
            turn.status, turn.answer = res.status, for_speech(res.answer, res.sources if res.status == "answered" else [])
        turn.tts_language = answer_language(turn.answer)
        audio, ext = self._timed(turn, "tts", self.tts.speak, turn.answer, turn.tts_language)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        out = self.out_dir / f"{audio_path.stem}_reply{ext}"
        out.write_bytes(audio)
        turn.out_audio = str(out)
        return turn
