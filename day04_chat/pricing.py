"""Token prices (USD per 1M tokens) and cost logging.

Prices from Anthropic's pricing page, checked Dec 2026. Update if they change.
Haiku 5.5 is tiered: prompts over 100k input tokens pay the higher rate.
"""

import csv
import os
from datetime import datetime
from pathlib import Path

# model -> list of (max_input_tokens, input_price, output_price), checked in order
PRICES: dict[str, list[tuple[float, float, float]]] = {
    "claude-haiku-5-5": [(100_000, 0.10, 0.50), (float("inf"), 0.50, 2.50)],
    "claude-sonnet-5-5": [(float("inf"), 2.00, 10.00)],
    "claude-opus-5-5": [(float("inf"), 4.00, 20.00)],
}
USD_TO_INR = float(os.getenv("USD_TO_INR", "88"))  # rough conversion; set in .env for accuracy

LOG_FIELDS = ["timestamp", "model", "input_tokens", "output_tokens", "cost_usd", "cost_inr", "latency_s"]


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    if model not in PRICES:
        raise KeyError(f"no price for {model!r}; add it to PRICES")
    for max_in, p_in, p_out in PRICES[model]:
        if input_tokens <= max_in:
            return (input_tokens * p_in + output_tokens * p_out) / 1_000_000
    raise AssertionError("unreachable: last tier is unbounded")


def log_call(path: str | Path, model: str, input_tokens: int, output_tokens: int, latency_s: float) -> dict:
    usd = cost_usd(model, input_tokens, output_tokens)
    row = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": f"{usd:.6f}",
        "cost_inr": f"{usd * USD_TO_INR:.4f}",
        "latency_s": f"{latency_s:.2f}",
    }
    path = Path(path)
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row
