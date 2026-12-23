"""Day 17: score payments for fraud risk with rules + Isolation Forest, explain the top 10.

Usage: python day17_risk/risk.py     -> prints top 10 with reasons + precision@10 per method,
                                        writes results/scored.csv and results/top10.md

Why both: rules give clear reasons a finance team can act on, but only catch patterns someone
thought of. Isolation Forest flags anything unusual (no labels needed) but can't say why by itself.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

HERE = Path(__file__).resolve().parent
APPROVAL_LIMIT = 100_000
RULE_WEIGHTS = {"duplicate": 1.0, "new_bank_account": 0.9, "just_under_approval_limit": 0.6, "amount_over_3x_median": 0.5}
W_RULES, W_ML = 0.6, 0.4


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("paid_on").copy()
    vend = df.groupby("vendor_id")
    df["dup_rank"] = df.groupby(["vendor_id", "invoice_no", "amount_inr"]).cumcount() + 1
    df["usual_account"] = vend["bank_account"].transform(lambda s: s.mode().iloc[0])
    df["median_amount"] = vend["amount_inr"].transform("median")
    df["amount_ratio"] = df["amount_inr"] / df["median_amount"]
    terms = (df["due_date"] - df["invoice_date"]).dt.days.clip(lower=1)
    df["pay_speed"] = (df["paid_on"] - df["invoice_date"]).dt.days / terms   # 0 = same day, 1 = on due date
    df["is_round_near_limit"] = ((df["amount_inr"] >= 0.9 * APPROVAL_LIMIT) & (df["amount_inr"] < APPROVAL_LIMIT)
                                 & (df["amount_inr"] % 500 == 0)).astype(int)
    return df.sort_values("payment_id")


def rule_flags(r) -> dict[str, str]:
    """Each rule that fires, with a one-line reason a finance person can check."""
    f = {}
    if r.dup_rank > 1:
        f["duplicate"] = f"same invoice {r.invoice_no} and amount already paid (copy #{r.dup_rank})"
    if r.bank_account != r.usual_account:
        f["new_bank_account"] = f"paid to {r.bank_account}, vendor normally uses {r.usual_account}"
    if r.is_round_near_limit:
        f["just_under_approval_limit"] = f"round Rs {r.amount_inr:,.0f}, just under the Rs 1,00,000 approval limit"
    if r.amount_ratio > 3:
        f["amount_over_3x_median"] = f"Rs {r.amount_inr:,.0f} is {r.amount_ratio:.1f}x this vendor's median"
    return f


ML_FEATURES = ["log_ratio", "pay_speed", "is_round_near_limit"]


def score(df: pd.DataFrame) -> pd.DataFrame:
    df = add_features(df)
    flags = df.apply(rule_flags, axis=1)
    df["rule_score"] = flags.map(lambda f: max((RULE_WEIGHTS[k] for k in f), default=0.0))
    df["rule_reasons"] = flags.map(lambda f: "; ".join(f.values()))

    df["log_ratio"] = np.log(df["amount_ratio"])
    X = df[ML_FEATURES].to_numpy()
    iso = IsolationForest(n_estimators=300, contamination="auto", random_state=0).fit(X)
    raw = -iso.score_samples(X)                                  # higher = more isolated = more unusual
    df["ml_score"] = (raw - raw.min()) / (raw.max() - raw.min())

    # Explain an ML flag by the feature furthest from normal (z-score), in words.
    sd = X.std(0)
    z = (X - X.mean(0)) / np.where(sd == 0, 1, sd)  # a constant feature (sd 0) is never "unusual"
    def ml_reason(i, r):
        k = ML_FEATURES[int(np.abs(z[i]).argmax())]
        if k == "pay_speed":
            return f"paid {int((r.paid_on - r.invoice_date).days)} day(s) after invoice vs {int((r.due_date - r.invoice_date).days)}-day terms"
        if k == "log_ratio":
            return f"amount {r.amount_ratio:.1f}x vendor median"
        return "round amount near approval limit"
    df["ml_reason"] = [ml_reason(i, r) for i, r in enumerate(df.itertuples())]
    df["risk"] = W_RULES * df["rule_score"] + W_ML * df["ml_score"]
    return df


def precision_at_k(df: pd.DataFrame, col: str, k: int = 10) -> float:
    return df.nlargest(k, col)["is_fraud"].mean()


def main() -> None:
    df = pd.read_csv(HERE / "data" / "payments_labelled.csv", parse_dates=["invoice_date", "due_date", "paid_on"])
    df = score(df)
    n_fraud = int(df["is_fraud"].sum())
    print("| Method | precision@10 | recall@22 (all frauds in top 22?) |\n|---|---|---|")
    for name, col in [("rules only", "rule_score"), ("Isolation Forest only", "ml_score"), ("combined", "risk")]:
        rec = df.nlargest(n_fraud, col)["is_fraud"].sum() / n_fraud
        print(f"| {name} | {precision_at_k(df, col):.1f} | {rec:.2f} |")

    top = df.nlargest(10, "risk")
    lines = ["| Rank | Payment | Vendor | Amount (Rs) | Risk | Why | Actually fraud? |", "|---|---|---|---|---|---|---|"]
    for rank, r in enumerate(top.itertuples(), start=1):
        why = r.rule_reasons or f"unusual (ML): {r.ml_reason}"
        lines.append(f"| {rank} | {r.payment_id} | {r.vendor_id} | {r.amount_inr:,.0f} | {r.risk:.2f} | {why} | "
                     f"{'yes, ' + r.fraud_type if r.is_fraud else 'no'} |")
    print("\n" + "\n".join(lines))
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / "top10.md").write_text("\n".join(lines) + "\n")
    df.drop(columns=["usual_account"]).to_csv(out / "scored.csv", index=False)

    missed = df[(df.is_fraud == 1)].nlargest(n_fraud, "risk")
    caught_by = df.nlargest(n_fraud, "risk")
    print("\nfraud types in combined top 22:", caught_by[caught_by.is_fraud == 1].fraud_type.value_counts().to_dict())
    rushed = df[df.fraud_type == "rushed_payment"]
    print("rank of each rushed_payment (no rule for it) by ML score:",
          sorted(int((df["ml_score"] > s).sum()) + 1 for s in rushed["ml_score"]),
          "| by combined:", sorted(int((df["risk"] > s).sum()) + 1 for s in rushed["risk"]))


if __name__ == "__main__":
    main()
