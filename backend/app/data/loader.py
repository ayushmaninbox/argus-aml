"""
loader.py — Read, normalise, and sample the IBM HI-Small AML dataset.

Public API
----------
load_data(path=None) -> pd.DataFrame
    Read the CSV once, cache in memory, return the cleaned DataFrame.

sample_data(df, normal_ratio=10, seed=42) -> pd.DataFrame
    Deterministic stratified sample: keep *all* laundering rows, down-sample
    normal rows to ``normal_ratio × laundering_count``.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Column mapping: raw CSV headers → clean snake_case names
# ---------------------------------------------------------------------------
# The CSV has a duplicate "Account" column; pandas silently renames the second
# to "Account.1".  We make the semantics explicit.
_COLUMN_MAP: dict[str, str] = {
    "Timestamp": "timestamp",
    "From Bank": "from_bank",
    "Account": "from_account",
    "To Bank": "to_bank",
    "Account.1": "to_account",
    "Amount Received": "amount_received",
    "Receiving Currency": "receiving_currency",
    "Amount Paid": "amount_paid",
    "Payment Currency": "payment_currency",
    "Payment Format": "payment_format",
    "Is Laundering": "is_laundering",
}

# ---------------------------------------------------------------------------
# In-process cache — the 326 MB CSV is read at most once per worker.
# ---------------------------------------------------------------------------
_CACHE: dict[str, pd.DataFrame] = {}


def load_data(path: Optional[Path] = None) -> pd.DataFrame:
    """Load and normalise the IBM AML transaction CSV.

    Steps
    -----
    1. Read CSV from *path* (defaults to ``settings.data_path``).
    2. Rename columns to snake_case (see ``_COLUMN_MAP``).
    3. Parse ``timestamp`` to ``datetime64[ns]``.
    4. Cast ``from_bank`` / ``to_bank`` to ``str`` (they're numeric bank codes).
    5. Convert ``is_laundering`` from float to ``int8`` (0 or 1).
    6. Down-cast categorical-like text columns to ``category`` dtype.
    7. Drop rows where both amount columns are null.
    8. Sort by ``timestamp`` ascending.

    The result is cached so subsequent calls return the same object instantly.

    Parameters
    ----------
    path : Path, optional
        Override the default CSV location from settings.

    Returns
    -------
    pd.DataFrame
        Cleaned, typed, timestamp-sorted transaction data.
    """
    cache_key = str(path or settings.data_path)

    if cache_key in _CACHE:
        logger.debug("Returning cached DataFrame (%s rows)", len(_CACHE[cache_key]))
        return _CACHE[cache_key]

    csv_path = Path(path) if path else settings.data_path
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {csv_path}. "
            "Download HI-Small_Trans.csv from the IBM AML dataset "
            "(see README) and place it in backend/data/."
        )

    logger.info("Reading CSV from %s …", csv_path)
    df = pd.read_csv(csv_path)

    # --- rename -----------------------------------------------------------
    df = df.rename(columns=_COLUMN_MAP)

    # --- timestamps -------------------------------------------------------
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="%Y/%m/%d %H:%M")

    # --- type casts -------------------------------------------------------
    df["from_bank"] = df["from_bank"].astype(str)
    df["to_bank"] = df["to_bank"].astype(str)
    df["is_laundering"] = df["is_laundering"].fillna(0).astype("int8")

    # Categoricals save ~50 % memory on repeated string columns
    for col in ("receiving_currency", "payment_currency", "payment_format"):
        df[col] = df[col].astype("category")

    # --- drop rows with no financial data ---------------------------------
    df = df.dropna(subset=["amount_received", "amount_paid"], how="all")

    # --- sort chronologically ---------------------------------------------
    df = df.sort_values("timestamp").reset_index(drop=True)

    logger.info(
        "Loaded %s rows, %s laundering-labelled (%.3f %%).",
        f"{len(df):,}",
        f"{int(df['is_laundering'].sum()):,}",
        df["is_laundering"].mean() * 100,
    )

    _CACHE[cache_key] = df
    return df


def sample_data(
    df: pd.DataFrame,
    *,
    normal_ratio: int = 10,
    seed: int = 42,
) -> pd.DataFrame:
    """Return a deterministic stratified sample of the transaction data.

    Keeps **every** laundering-labelled row and samples
    ``normal_ratio × laundering_count`` normal rows, giving a more balanced
    dataset suitable for real-time analysis and model training.

    Parameters
    ----------
    df : pd.DataFrame
        The full, cleaned DataFrame from :func:`load_data`.
    normal_ratio : int
        How many normal rows to keep per laundering row.  Default ``10``
        yields ~37 K rows with a ~9 % laundering base rate.
    seed : int
        Random seed for reproducibility.  Default ``42``.

    Returns
    -------
    pd.DataFrame
        Sampled DataFrame, shuffled and index-reset.
    """
    laundering = df[df["is_laundering"] == 1]
    normal = df[df["is_laundering"] == 0]

    n_normal = min(len(normal), normal_ratio * len(laundering))
    normal_sampled = normal.sample(n=n_normal, random_state=seed)

    sampled = pd.concat([laundering, normal_sampled], ignore_index=True)
    sampled = sampled.sample(frac=1, random_state=seed).reset_index(drop=True)

    logger.info(
        "Sampled %s rows: %s laundering + %s normal (ratio 1:%d).",
        f"{len(sampled):,}",
        f"{len(laundering):,}",
        f"{n_normal:,}",
        normal_ratio,
    )
    return sampled
