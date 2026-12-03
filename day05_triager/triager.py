"""Ticket Triager: free-text equipment complaint -> validated JSON.

Usage:
    python day05_triager/triager.py "Ventilator at City Care alarming, patient on it"
    python day05_triager/triager.py --prompt v1 "..."
"""

import argparse
import json
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from pydantic import ValidationError

from schema import TOOL, Triage

PROMPTS = Path(__file__).parent / "prompts"


def load_prompt(version: str) -> str:
    return (PROMPTS / f"{version}.txt").read_text()


def _call(client, model: str, system: str, messages: list[dict]):
    return client.messages.create(
        model=model,
        max_tokens=400,
        temperature=0,  # deterministic as possible for evaluation
        system=system,
        tools=[TOOL],
        tool_choice={"type": "tool", "name": TOOL["name"]},  # force a structured answer
        messages=messages,
    )


def triage(client, complaint: str, model: str, prompt_version: str = "v2") -> Triage:
    """Return a validated Triage. Retries once, telling the model what failed validation."""
    system = load_prompt(prompt_version)
    messages = [{"role": "user", "content": f"<complaint>\n{complaint}\n</complaint>"}]
    resp = _call(client, model, system, messages)
    tool_use = next(b for b in resp.content if b.type == "tool_use")
    try:
        return Triage.model_validate(tool_use.input)
    except ValidationError as e:
        messages += [
            {"role": "assistant", "content": resp.content},
            {"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": tool_use.id, "is_error": True,
                "content": f"Validation failed, call record_triage again with valid values:\n{e}",
            }]},
        ]
        resp = _call(client, model, system, messages)
        tool_use = next(b for b in resp.content if b.type == "tool_use")
        return Triage.model_validate(tool_use.input)  # second failure is raised to the caller


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("complaint")
    ap.add_argument("--prompt", default="v2", choices=["v1", "v2"])
    ap.add_argument("--model", default=os.getenv("LLM_MODEL", "claude-haiku-5-5"))
    args = ap.parse_args()
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY missing in .env")
    result = triage(anthropic.Anthropic(), args.complaint, args.model, args.prompt)
    print(json.dumps(result.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
