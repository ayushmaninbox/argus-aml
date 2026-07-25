"""Feature Engineering Tool — account-level AML behaviour features.

Built on demand for the slice the query selected. Produces exactly the
feature families the problem statement names: transaction frequency, rolling
sums, amount deviation, velocity, and rapid cash-out — plus fan-in/fan-out
degrees and sub-threshold (structuring) counts.

The ground-truth `is_laundering` label is deliberately NEVER used here:
detection must stand on behaviour alone; labels are only for validation.
"""

import numpy as np
import pandas as pd

CTR_THRESHOLD = 10_000.0  # the reporting threshold structurers stay under
SUB_BAND_LOW = 8_500.0    # "just under" band: [8500, 10000)
PASS_WINDOW = pd.Timedelta("24h")


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row of behaviour features per account."""
    out_g = df.groupby("from_account", observed=True)
    in_g = df.groupby("to_account", observed=True)

    feats = pd.DataFrame(
        {
            "out_count": out_g.size(),
            "out_total": out_g["amount_paid"].sum(),
            "out_mean": out_g["amount_paid"].mean(),
            "out_std": out_g["amount_paid"].std(),
            "out_max": out_g["amount_paid"].max(),
            "fan_out": out_g["to_account"].nunique(),
        }
    )
    feats = feats.join(
        pd.DataFrame(
            {
                "in_count": in_g.size(),
                "in_total": in_g["amount_paid"].sum(),
                "fan_in": in_g["from_account"].nunique(),
            }
        ),
        how="outer",
    )

    # ── sub-threshold (structuring / smurfing) counts ─────────────────────
    sub = df[
        (df["amount_paid"] >= SUB_BAND_LOW) & (df["amount_paid"] < CTR_THRESHOLD)
    ]
    feats = feats.join(
        sub.groupby("from_account", observed=True)["amount_paid"]
        .agg(sub10k_out_count="count", sub10k_out_total="sum"),
        how="left",
    )
    sub_in = sub.groupby("to_account", observed=True)
    feats = feats.join(
        pd.DataFrame(
            {
                "sub10k_in_count": sub_in.size(),
                "sub10k_in_senders": sub_in["from_account"].nunique(),
            }
        ),
        how="left",
    )

    # ── velocity & rolling sums (time-windowed, per account) ─────────────
    ordered = df.sort_values(["from_account", "timestamp"])
    rolled = ordered.groupby("from_account", observed=True).rolling(
        "24h", on="timestamp"
    )["amount_paid"]
    per_txn_count = rolled.count().reset_index(level=0)
    feats = feats.join(
        per_txn_count.groupby("from_account", observed=True)["amount_paid"]
        .max()
        .rename("max_txns_24h"),
        how="left",
    )
    rolled72 = ordered.groupby("from_account", observed=True).rolling(
        "72h", on="timestamp"
    )["amount_paid"]
    per_txn_sum = rolled72.sum().reset_index(level=0)
    feats = feats.join(
        per_txn_sum.groupby("from_account", observed=True)["amount_paid"]
        .max()
        .rename("max_sum_72h"),
        how="left",
    )

    # ── pass-through & rapid cash-out ─────────────────────────────────────
    inflows = (
        df[["to_account", "timestamp"]]
        .rename(columns={"to_account": "account"})
        .sort_values("timestamp")
    )
    outflows = (
        df[["from_account", "timestamp", "amount_paid", "payment_format"]]
        .rename(columns={"from_account": "account"})
        .sort_values("timestamp")
    )
    matched = pd.merge_asof(
        outflows,
        inflows.assign(inflow_ts=inflows["timestamp"]),
        on="timestamp",
        by="account",
        direction="backward",
    )
    gap = matched["timestamp"] - matched["inflow_ts"]
    matched["quick"] = gap.notna() & (gap <= PASS_WINDOW)
    quick_out = (
        matched[matched["quick"]]
        .groupby("account", observed=True)["amount_paid"]
        .sum()
        .rename("quick_out_total")
    )
    cash_quick_out = (
        matched[matched["quick"] & (matched["payment_format"] == "Cash")]
        .groupby("account", observed=True)["amount_paid"]
        .sum()
        .rename("cash_quick_out_total")
    )
    feats = feats.join(quick_out, how="left").join(cash_quick_out, how="left")

    feats = feats.fillna(0.0)

    with np.errstate(divide="ignore", invalid="ignore"):
        feats["passthrough_24h_ratio"] = np.clip(
            np.where(feats["in_total"] > 0, feats["quick_out_total"] / feats["in_total"], 0.0),
            0.0,
            1.0,
        )
        feats["cash_out_24h_ratio"] = np.clip(
            np.where(feats["in_total"] > 0, feats["cash_quick_out_total"] / feats["in_total"], 0.0),
            0.0,
            1.0,
        )
        # amount deviation: how far the account's largest payment sits from
        # its own typical behaviour
        feats["amount_z"] = np.where(
            feats["out_std"] > 0,
            (feats["out_max"] - feats["out_mean"]) / feats["out_std"],
            0.0,
        )

    feats.index.name = "account"
    return feats
