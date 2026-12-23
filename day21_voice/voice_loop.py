"""Run every clip through STT -> RAG -> TTS and write latency.md (ms per stage + WER per clip).

Usage:
    bash day21_voice/make_clips.sh             # Mac: create the 5 test clips (or record your own)
    python day21_voice/voice_loop.py           # needs SARVAM_API_KEY (or DEEPGRAM_API_KEY) + ANTHROPIC_API_KEY
    python day21_voice/voice_loop.py --stt deepgram --tts deepgram
"""

import argparse
import json
import os
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "day08_ingestion"), str(ROOT / "day09_retrieval"), str(ROOT / "day10_rag")]

from dotenv import load_dotenv  # noqa: E402

load_dotenv()
from voice.pipeline import VoicePipeline  # noqa: E402
from voice.providers import make_stt, make_tts  # noqa: E402
from voice.wer import wer  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stt", default=os.getenv("STT_PROVIDER", "sarvam"), choices=["sarvam", "deepgram"])
    ap.add_argument("--tts", default=os.getenv("TTS_PROVIDER", "sarvam"), choices=["sarvam", "deepgram"])
    args = ap.parse_args()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY missing in .env")
    import anthropic
    from rag import RAG

    stt, tts = make_stt(args.stt), make_tts(args.tts)
    pipe = VoicePipeline(stt, RAG(client=anthropic.Anthropic()), tts, HERE / "data" / "replies")
    clips = json.loads((HERE / "data" / "clips.json").read_text())
    rows, totals = [], []
    for c in clips:
        path = HERE / "data" / "clips" / c["file"]
        if not path.exists():
            print(f"skip {c['file']}: not found (run make_clips.sh or record it)")
            continue
        t = pipe.run(path)
        w = wer(c["text"], t.transcript)
        totals.append(t.total_ms)
        rows.append(f"| {c['file']} | {c['lang']} | {t.ms['stt']:.0f} | {t.ms.get('llm', 0):.0f} | {t.ms['tts']:.0f} | "
                    f"**{t.total_ms:.0f}** | {w:.2f} | {t.status} | {t.transcript[:60]} |")
        print(rows[-1])
    if not rows:
        sys.exit("no clips found")
    stage_note = (f"\n**Median total: {statistics.median(totals):.0f} ms** over {len(totals)} clips "
                  f"(STT {stt.name}, TTS {tts.name}, LLM {os.getenv('LLM_MODEL', 'claude-haiku-5-5')}).\n")
    (HERE / "latency.md").write_text(
        "# Day 21 — voice latency\n\n| Clip | Lang | STT ms | LLM ms | TTS ms | Total ms | WER | Status | Transcript |\n"
        "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n" + stage_note)
    print(stage_note)


if __name__ == "__main__":
    main()
