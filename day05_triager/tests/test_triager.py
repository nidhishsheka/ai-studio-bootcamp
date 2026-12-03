"""Offline tests: a fake client returns canned tool calls."""

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from evaluate import score, summarise
from schema import Triage
from triager import triage

GOOD = {"equipment": "ventilator", "urgency": "critical", "hospital": "City Care",
        "next_action": "emergency_dispatch", "reason": "Patient on a failing ventilator."}
BAD = dict(GOOD, urgency="super-urgent")


def tool_response(payload):
    return SimpleNamespace(content=[SimpleNamespace(type="tool_use", id="tu_1", name="record_triage", input=payload)])


class FakeClient:
    def __init__(self, *payloads):
        self.payloads, self.calls = list(payloads), []
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        return tool_response(self.payloads.pop(0))


def test_valid_output_and_forced_tool():
    c = FakeClient(GOOD)
    t = triage(c, "vent alarm", "claude-haiku-5-5", "v2")
    assert t.urgency == "critical"
    assert c.calls[0]["tool_choice"] == {"type": "tool", "name": "record_triage"}
    assert "<complaint>" in c.calls[0]["messages"][0]["content"]  # complaint is delimited as data


def test_retries_once_on_invalid_then_succeeds():
    c = FakeClient(BAD, GOOD)
    assert triage(c, "x", "m").urgency == "critical"
    retry_msg = c.calls[1]["messages"][-1]["content"][0]
    assert retry_msg["is_error"] and "urgency" in retry_msg["content"]


def test_gives_up_after_second_invalid():
    with pytest.raises(ValidationError):
        triage(FakeClient(BAD, BAD), "x", "m")


def test_hospital_can_be_null():
    assert Triage.model_validate(dict(GOOD, hospital=None)).hospital is None


def test_scoring():
    gold = {"equipment": "ecg", "urgency": "low", "hospital": None, "next_action": "schedule_visit"}
    pred = {"equipment": "ecg", "urgency": "medium", "hospital": None, "next_action": "schedule_visit"}
    ok = score(pred, gold)
    assert ok == {"equipment": True, "urgency": False, "hospital": True, "next_action": True}
    rows = [{f"{f}_ok": v for f, v in ok.items()}, {f"{f}_ok": True for f in ok}]
    s = summarise(rows)
    assert s["all_fields_correct"] == 1 and s["per_field"]["urgency"] == 0.5


def test_samples_file_is_valid():
    from pathlib import Path
    lines = (Path(__file__).parent.parent / "data" / "samples.jsonl").read_text().splitlines()
    assert len(lines) == 20
    for line in lines:  # every gold label must itself pass the schema
        Triage.model_validate({**json.loads(line)["gold"], "reason": "x"})
