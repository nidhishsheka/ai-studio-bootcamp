import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from tickets import Priority, Ticket, load_tickets

HEADER = "ticket_id,hospital,equipment,serial_no,issue,priority,status,opened_on,closed_on,amc_covered\n"
GOOD = "TKT-0001,City Care,Ventilator,VNT-1,Low pressure alarm,critical,closed,2026-10-02,2026-10-03,true\n"
DATA = Path(__file__).parent.parent / "data" / "tickets.csv"


def write_csv(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "t.csv"
    p.write_text(body, encoding="utf-8")
    return p


def test_valid_row(tmp_path):
    res = load_tickets(write_csv(tmp_path, HEADER + GOOD))
    assert len(res.valid) == 1 and not res.errors
    t = res.valid[0]
    assert t.priority is Priority.CRITICAL and t.amc_covered is True


def test_missing_field(tmp_path):
    row = GOOD.replace("City Care", "")
    res = load_tickets(write_csv(tmp_path, HEADER + row))
    assert not res.valid
    assert any("hospital" in m for m in res.errors[0].messages)


def test_bad_date(tmp_path):
    row = GOOD.replace("2026-10-02", "02-10-2026")
    res = load_tickets(write_csv(tmp_path, HEADER + row))
    assert res.errors[0].line == 2
    assert any("opened_on" in m for m in res.errors[0].messages)


def test_bad_enum():
    with pytest.raises(ValidationError, match="priority"):
        Ticket.model_validate({
            "ticket_id": "TKT-0002", "hospital": "City Care", "equipment": "Pump",
            "serial_no": "INF-1", "issue": "Occlusion alarm", "priority": "urgent",
            "status": "open", "opened_on": "2026-10-05", "amc_covered": "false",
        })


def test_empty_file(tmp_path, caplog):
    with caplog.at_level(logging.INFO):
        res = load_tickets(write_csv(tmp_path, HEADER))
    assert res.valid == [] and res.errors == []
    assert "0 valid, 0 invalid" in caplog.text


def test_closed_before_opened(tmp_path):
    row = GOOD.replace("2026-10-03", "2026-09-30")
    res = load_tickets(write_csv(tmp_path, HEADER + row))
    assert "before opened_on" in res.errors[0].messages[0]


def test_sample_file_counts():
    res = load_tickets(DATA)
    # Lines 10-16 are deliberately broken (blank hospital, bad date, bad enum,
    # bad id, closed before opened, closed without date, bad bool).
    assert (len(res.valid), len(res.errors)) == (8, 7)
