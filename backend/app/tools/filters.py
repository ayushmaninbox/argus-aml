"""Apply the agent's extracted QueryFilters to the transactions frame.

Every tool downstream operates on the slice this returns — "load the dataset
and apply only the preprocessing relevant to the query".
"""

from datetime import timedelta

import pandas as pd

from ..models.schemas import QueryFilters


def resolve_customer_accounts(customer: str, accounts: pd.DataFrame) -> list[str]:
    """Map a customer reference to account numbers.

    Accepts an entity id (hex-ish), or a '#4521'-style suffix / bare number
    matching the synthetic entity names ("Corporation #4521", …).
    """
    ref = customer.strip()
    number = ref.lstrip("#")
    by_id = accounts[accounts["entity_id"].str.fullmatch(ref, case=False, na=False)]
    if not by_id.empty:
        return by_id["account"].tolist()
    by_name = accounts[
        accounts["entity_name"].str.endswith(f"#{number}", na=False)
    ]
    return by_name["account"].tolist()


def apply_filters(
    df: pd.DataFrame,
    f: QueryFilters,
    accounts: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Return (filtered_frame, summary-of-what-was-applied)."""
    applied: dict = {"rows_before": int(len(df))}
    out = df

    # Relative windows anchor to the DATASET's max date, never today() —
    # the data spans 2022-09-01 → 2022-09-18.
    if f.last_n_days is not None:
        anchor = out["timestamp"].max()
        cutoff = anchor - timedelta(days=f.last_n_days)
        out = out[out["timestamp"] >= cutoff]
        applied["last_n_days"] = {"days": f.last_n_days, "cutoff": str(cutoff)}
    if f.date_from is not None:
        out = out[out["timestamp"] >= f.date_from]
        applied["date_from"] = str(f.date_from)
    if f.date_to is not None:
        out = out[out["timestamp"] <= f.date_to]
        applied["date_to"] = str(f.date_to)

    if f.min_amount is not None:
        out = out[out["amount_paid"] >= f.min_amount]
        applied["min_amount"] = f.min_amount
    if f.max_amount is not None:
        out = out[out["amount_paid"] <= f.max_amount]
        applied["max_amount"] = f.max_amount

    if f.currency:
        out = out[out["payment_currency"] == f.currency]
        applied["currency"] = f.currency
    if f.payment_format:
        out = out[out["payment_format"] == f.payment_format]
        applied["payment_format"] = f.payment_format
    if f.bank:
        out = out[(out["from_bank"] == f.bank) | (out["to_bank"] == f.bank)]
        applied["bank"] = f.bank

    target_accounts: list[str] = []
    if f.account:
        target_accounts = [f.account]
        applied["account"] = f.account
    elif f.customer and accounts is not None:
        target_accounts = resolve_customer_accounts(f.customer, accounts)
        applied["customer"] = {"ref": f.customer, "accounts": target_accounts}
    if target_accounts:
        out = out[
            out["from_account"].isin(target_accounts)
            | out["to_account"].isin(target_accounts)
        ]

    applied["rows_after"] = int(len(out))
    return out, applied
