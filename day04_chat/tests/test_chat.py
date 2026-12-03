"""Tests run without an API key: the Anthropic client is replaced by a fake."""

import csv
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from chat import run_turn
from pricing import cost_usd


class FakeStream:
    def __init__(self, chunks, in_tok, out_tok):
        self.text_stream = iter(chunks)
        self._final = SimpleNamespace(
            content=[SimpleNamespace(text="".join(chunks))],
            usage=SimpleNamespace(input_tokens=in_tok, output_tokens=out_tok),
        )

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self._final


class FakeClient:
    def __init__(self, fail_times=0):
        self.calls = []
        self.fail_times = fail_times
        self.messages = self

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail_times:
            self.fail_times -= 1
            req = httpx.Request("POST", "https://api.anthropic.com")
            raise anthropic.RateLimitError("429", response=httpx.Response(429, request=req), body=None)
        return FakeStream(["Check ", "the ", "O2 sensor."], 120, 8)


def test_cost_tiers():
    assert cost_usd("claude-haiku-5-5", 1_000_000, 0) == pytest.approx(0.50)  # >100k tier
    assert cost_usd("claude-haiku-5-5", 10_000, 1_000) == pytest.approx(0.0015)
    with pytest.raises(KeyError):
        cost_usd("unknown-model", 1, 1)


def test_turn_streams_logs_and_keeps_history(tmp_path):
    client, out, history = FakeClient(), [], [{"role": "user", "content": "alarm?"}]
    log = tmp_path / "log.csv"
    row = run_turn(client, "claude-haiku-5-5", "sys", history, 0.2, write=out.append, log_path=log)
    assert "".join(out) == "Check the O2 sensor.\n"
    assert history[-1] == {"role": "assistant", "content": "Check the O2 sensor."}
    rows = list(csv.DictReader(open(log)))
    assert rows[0]["input_tokens"] == "120" and rows[0]["output_tokens"] == "8"
    assert row["cost_usd"] == f"{(120 * 0.10 + 8 * 0.50) / 1e6:.6f}"


def test_retries_on_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(run_turn.retry, "sleep", lambda s: None)  # don't actually wait in tests
    client = FakeClient(fail_times=2)
    run_turn(client, "claude-haiku-5-5", "s", [{"role": "user", "content": "hi"}], 0.7,
             write=lambda s: None, log_path=tmp_path / "l.csv")
    assert len(client.calls) == 3
