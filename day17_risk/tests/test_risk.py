from pathlib import Path

import pandas as pd
import pytest

from risk import precision_at_k, rule_flags, score

DATA = Path(__file__).resolve().parents[1] / "data" / "payments_labelled.csv"


def payments(**over):
    base = dict(payment_id=[1, 2, 3], vendor_id=["V1"] * 3, invoice_no=["A", "B", "C"],
                invoice_date=pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]),
                due_date=pd.to_datetime(["2026-01-31", "2026-03-03", "2026-03-31"]),
                paid_on=pd.to_datetime(["2026-01-20", "2026-02-20", "2026-03-20"]),
                amount_inr=[10000.0, 11000.0, 12000.0], bank_account=["ACC1"] * 3, is_fraud=[0, 0, 0])
    base.update(over)
    return pd.DataFrame(base)


def test_clean_payments_trigger_no_rules():
    df = score(payments())
    assert (df["rule_score"] == 0).all() and df["rule_reasons"].eq("").all()


def test_duplicate_flags_only_the_second_payment():
    df = score(payments(invoice_no=["A", "A", "C"], amount_inr=[10000.0, 10000.0, 12000.0]))
    assert list(df["rule_score"]) == [0.0, 1.0, 0.0]
    assert "already paid" in df.loc[df.payment_id == 2, "rule_reasons"].item()


def test_new_bank_account_and_near_limit():
    df = score(payments(bank_account=["ACC1", "ACC1", "ACC9"], amount_inr=[10000.0, 99000.0, 12000.0]))
    assert "just under" in df.loc[df.payment_id == 2, "rule_reasons"].item()
    assert "vendor normally uses ACC1" in df.loc[df.payment_id == 3, "rule_reasons"].item()


def test_precision_at_k():
    df = pd.DataFrame({"s": [0.9, 0.8, 0.1], "is_fraud": [1, 0, 1]})
    assert precision_at_k(df, "s", k=2) == 0.5


def test_full_dataset_top10_are_fraud():
    df = score(pd.read_csv(DATA, parse_dates=["invoice_date", "due_date", "paid_on"]))
    assert precision_at_k(df, "risk") == 1.0
    assert 0 <= df["ml_score"].min() and df["ml_score"].max() == pytest.approx(1.0)
