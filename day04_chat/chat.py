"""Streaming CLI chatbot that logs tokens and estimated cost per call.

Usage:
    python day04_chat/chat.py                       # uses LLM_MODEL from .env
    python day04_chat/chat.py --temperature 0.2 --system "Answer in one line."
Commands inside the chat: /cost (session total), /reset (clear history), /quit
"""

import argparse
import os
import sys
import time
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from pricing import cost_usd, log_call

LOG_PATH = Path(__file__).parent / "cost_log.csv"
RETRYABLE = (anthropic.RateLimitError, anthropic.InternalServerError, anthropic.APIConnectionError)


@retry(
    retry=retry_if_exception_type(RETRYABLE),
    wait=wait_exponential(multiplier=1, min=1, max=20),  # 1s, 2s, 4s, ... capped at 20s
    stop=stop_after_attempt(4),
    reraise=True,
)
def run_turn(client, model: str, system: str, history: list[dict], temperature: float,
             write=sys.stdout.write, log_path: Path = LOG_PATH) -> dict:
    """Send the conversation, stream the reply to `write`, log usage. Returns the log row."""
    start = time.perf_counter()
    with client.messages.stream(
        model=model, max_tokens=1024, system=system, messages=history, temperature=temperature,
    ) as stream:
        for text in stream.text_stream:
            write(text)
        final = stream.get_final_message()
    write("\n")
    history.append({"role": "assistant", "content": final.content[0].text})
    u = final.usage
    return log_call(log_path, model, u.input_tokens, u.output_tokens, time.perf_counter() - start)


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.getenv("LLM_MODEL", "claude-haiku-5-5"))
    ap.add_argument("--system", default="You are a concise assistant for hospital equipment service engineers.")
    ap.add_argument("--temperature", type=float, default=0.7)
    args = ap.parse_args()

    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY missing: copy .env.example to .env and add your key")
    client = anthropic.Anthropic(max_retries=0)  # retries handled by tenacity above

    history: list[dict] = []
    session_usd = 0.0
    print(f"Chatting with {args.model} (temperature {args.temperature}). /cost /reset /quit")
    while True:
        try:
            user = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user:
            continue
        if user == "/quit":
            break
        if user == "/reset":
            history.clear()
            print("history cleared")
            continue
        if user == "/cost":
            print(f"session cost: ${session_usd:.6f}")
            continue

        history.append({"role": "user", "content": user})
        print("bot> ", end="", flush=True)
        try:
            row = run_turn(client, args.model, args.system, history, args.temperature)
        except anthropic.APIError as e:
            history.pop()  # drop the unanswered user turn
            print(f"\n[error] {e}")
            continue
        session_usd += cost_usd(args.model, row["input_tokens"], row["output_tokens"])
        print(f"[{row['input_tokens']} in / {row['output_tokens']} out tokens · ${row['cost_usd']} · {row['latency_s']}s]")
    print(f"bye — session cost ${session_usd:.6f}, log: {LOG_PATH}")


if __name__ == "__main__":
    main()
