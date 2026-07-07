"""
kpis.py — Scalar KPI computations over a (filtered) DataFrame.

Every function is pure: it accepts a DataFrame and returns a Python scalar.
No Streamlit calls here — rendering happens in app.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def total_requests(df: pd.DataFrame) -> int:
    return len(df)


def approved_count(df: pd.DataFrame) -> int:
    if "Status" not in df.columns:
        return 0
    return int((df["Status"] == "Approved").sum())


def pending_count(df: pd.DataFrame) -> int:
    if "Status" not in df.columns:
        return 0
    return int((df["Status"] == "Pending").sum())


def total_spend(df: pd.DataFrame) -> float:
    if "Total Expenses" not in df.columns or len(df) == 0:
        return 0.0
    return float(df["Total Expenses"].sum())


def avg_spend(df: pd.DataFrame) -> float:
    if "Total Expenses" not in df.columns or len(df) == 0:
        return 0.0
    return float(df["Total Expenses"].mean())


def approval_rate(df: pd.DataFrame) -> float:
    """Returns a ratio in [0, 1]; safe against empty DataFrames."""
    if len(df) == 0:
        return 0.0
    return approved_count(df) / len(df)


def avg_approval_hours(df: pd.DataFrame) -> float:
    """
    Average approval turnaround in hours for *Approved* rows only.
    Returns np.nan when no approved rows have turnaround data.
    """
    if "approval_hours" not in df.columns or "Status" not in df.columns:
        return np.nan
    vals = df.loc[df["Status"] == "Approved", "approval_hours"].dropna()
    return float(vals.mean()) if len(vals) > 0 else np.nan


def avg_trip_days(df: pd.DataFrame) -> float:
    """Average trip length in calendar days; np.nan when unavailable."""
    if "trip_days" not in df.columns or len(df) == 0:
        return np.nan
    vals = df["trip_days"].dropna()
    return float(vals.mean()) if len(vals) > 0 else np.nan
