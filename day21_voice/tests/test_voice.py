import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import voice.providers as providers
from voice.pipeline import VoicePipeline, for_speech
from voice.providers import SarvamSTT, SarvamTTS, Transcript, answer_language
from voice.wer import wer


class FakeSTT:
    name = "fake-stt"

    def __init__(self, text, delay=0.01):
        self.text, self.delay = text, delay

    def transcribe(self, path):
        time.sleep(self.delay)
        return Transcript(self.text, "en-IN")


class FakeTTS:
    name = "fake-tts"

    def __init__(self):
        self.spoken = []

    def speak(self, text, language):
        self.spoken.append((text, language))
        return b"RIFFfake", ".wav"


class FakeRAG:
    def __init__(self, answer="Switch to cylinder supply [1].", status="answered"):
        self.answer_text, self.status, self.asked = answer, status, []

    def answer(self, q):
        self.asked.append(q)
        src = SimpleNamespace(source="aerovent_v300_ventilator.pdf", page=1)
        return SimpleNamespace(answer=self.answer_text, status=self.status, sources=[src])


def test_turn_times_every_stage_and_speaks_without_markers(tmp_path):
    tts, rag = FakeTTS(), FakeRAG()
    turn = VoicePipeline(FakeSTT("ventilator O2 supply fail", delay=0.05), rag, tts, tmp_path).run(tmp_path / "clip.wav")
    assert set(turn.ms) == {"stt", "llm", "tts"} and turn.ms["stt"] >= 50
    assert turn.total_ms == pytest.approx(sum(turn.ms.values()), abs=0.2)
    assert rag.asked == ["ventilator O2 supply fail"]
    spoken, lang = tts.spoken[0]
    assert "[1]" not in spoken and spoken.endswith("Source: AeroVent V300 manual, page 1.") and lang == "en-IN"
    assert Path(turn.out_audio).read_bytes() == b"RIFFfake"


def test_silence_skips_the_llm(tmp_path):
    rag = FakeRAG()
    turn = VoicePipeline(FakeSTT("  "), rag, FakeTTS(), tmp_path).run(tmp_path / "c.wav")
    assert turn.status == "no_speech" and rag.asked == [] and "llm" not in turn.ms


def test_refusal_is_spoken_without_a_source():
    assert for_speech("I don't know based on the available manuals.", []) == "I don't know based on the available manuals."


def test_reply_language_follows_the_answer():
    assert answer_language("பேட்டரி 90 நிமிடங்கள்") == "ta-IN" and answer_language("90 minutes") == "en-IN"


def test_wer():
    assert wer("the drip pump says blocked", "the drip pump says blocked") == 0.0
    assert wer("the drip pump says blocked", "the trip pump blocked") == pytest.approx(2 / 5)
    assert wer("வென்டிலேட்டர் பேட்டரி", "வென்டிலேட்டர் பேட்டரி") == 0.0   # Tamil words stay whole


def test_sarvam_requests_match_the_documented_api(monkeypatch, tmp_path):
    monkeypatch.setenv("SARVAM_API_KEY", "sk-test")
    seen = {}

    def fake_post(url, **kw):
        seen[url] = kw
        body = {"transcript": "pump door latch", "language_code": "ta-IN"} if "speech-to-text" in url \
            else {"audios": ["UklGRg=="]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))
    monkeypatch.setattr(providers.httpx, "post", fake_post)
    clip = tmp_path / "c.wav"
    clip.write_bytes(b"RIFF")
    assert SarvamSTT().transcribe(clip) == Transcript("pump door latch", "ta-IN")
    stt = seen["https://api.sarvam.ai/speech-to-text"]
    assert stt["headers"]["api-subscription-key"] == "sk-test"
    assert stt["data"] == {"model": "saaras:v4", "mode": "codemix", "language_code": "unknown"}
    audio, ext = SarvamTTS().speak("hello", "en-IN")
    assert audio == b"RIFF" and ext == ".wav"
    assert seen["https://api.sarvam.ai/text-to-speech"]["json"]["model"] == "bulbul:v4-flash"


def test_missing_key_fails_clearly(monkeypatch, tmp_path):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SARVAM_API_KEY"):
        SarvamTTS().speak("hi", "en-IN")
