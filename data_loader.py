"""
data_loader.py — Load, clean, and feature-engineer the Travel Request Excel export.

All heavy work is wrapped in @st.cache_data so Streamlit never re-runs it on
every user interaction. The function accepts raw bytes (from a Streamlit
UploadedFile) or falls back to the bundled sample on disk.
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st
from dateutil.parser import parse as dateutil_parse

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Checked in order; first path that exists wins.
_FALLBACK_PATHS: list[Path] = [
    Path("data/Travel_Request_List__1_.xlsx"),
    Path("data/Travel Request List (1).xlsx"),
    Path("Travel_Request_List__1_.xlsx"),
    Path("Travel Request List (1).xlsx"),
]

_SHEET_NAME = "Travel Request List (1)"

# Money columns as they appear in the raw sheet (typos preserved).
_MONEY_COLS = [
    "Total Expenses",
    "Transportation Expense",
    "Hotel Bill",
    "Per Deim",       # sic — Per Diem
    "MIscellaneous",  # sic
]

# Date columns — names AFTER header whitespace is stripped.
_DATE_COLS = [
    "Submission Time",
    "Approve/Reject Time",
    "Depart Date",    # raw sheet has trailing space → stripped to "Depart Date"
    "Return Date",
]

# Department normalisation map.
_DEPT_MAP: dict[str, str] = {
    "Service Department": "Service",
    "Sales Department":   "Sales",
}

# Parses: "Customer Meeting / Sales Pitch_06/09~06/10/25 (2 Days)"
# Groups: purpose | start_mmdd | end_mmddy | days (optional)
_TP_RE = re.compile(
    r"^(?P<purpose>.+?)"            # purpose text (lazy — stop at first _)
    r"_(?P<start_mmdd>\d{1,2}/\d{1,2})"   # start date without year e.g. 06/09
    r"~(?P<end_mmddy>\d{1,2}/\d{1,2}/\d{2,4})"  # end date with year e.g. 06/10/25
    r"(?:\s*\((?P<days>\d+)\s*Days?\))?",  # optional "(N Days)"
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Loading & cleaning data…")
def load_data(file_bytes: Optional[bytes] = None) -> pd.DataFrame:
    """
    Load the Excel file and return a fully-cleaned, feature-engineered DataFrame.

    Parameters
    ----------
    file_bytes : bytes, optional
        Raw bytes from a Streamlit UploadedFile (call `uploaded.getvalue()`).
        When None, falls back to the bundled sample file on disk.
    """
    raw = _read_excel(file_bytes)
    df  = _clean(raw.copy())
    df  = _feature_engineer(df)
    return df


# ---------------------------------------------------------------------------
# Step 1 — Read raw Excel
# ---------------------------------------------------------------------------

def _read_excel(file_bytes: Optional[bytes]) -> pd.DataFrame:
    """Read the raw sheet without dtype assumptions (everything as str first)."""
    if file_bytes is not None:
        source: object = io.BytesIO(file_bytes)
    else:
        source = None
        for p in _FALLBACK_PATHS:
            if p.exists():
                source = p
                break

    if source is None:
        st.error(
            "❌ Excel file not found. Upload it via the sidebar, "
            "or place it at `data/Travel_Request_List__1_.xlsx`."
        )
        st.stop()

    return pd.read_excel(
        source,
        sheet_name=_SHEET_NAME,
        engine="openpyxl",
        dtype=str,  # coerce types deliberately below — safer on messy data
    )


# ---------------------------------------------------------------------------
# Step 2 — Basic cleaning
# ---------------------------------------------------------------------------

def _clean(df: pd.DataFrame) -> pd.DataFrame:
    """
    Column-level cleaning:
      • Strip all column-header whitespace (removes hidden trailing spaces).
      • Coerce money columns to int (fill NaN → 0).
      • Coerce date columns to datetime (errors='coerce' → NaT).
      • Clean Name & Manager fields (strip "MT-PH,#..." suffix).
      • Normalise Department.
      • Parse Birthday compound field.
    """
    # ── Strip column names ─────────────────────────────────────────────────────
    # "Depart Date " → "Depart Date", "Return ETD Time " → "Return ETD Time", etc.
    df.columns = [c.strip() if isinstance(c, str) else c for c in df.columns]

    # ── Money → int ────────────────────────────────────────────────────────────
    for col in _MONEY_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    # ── Dates → datetime ───────────────────────────────────────────────────────
    for col in _DATE_COLS:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # ── Travel Request ID → nullable int ──────────────────────────────────────
    if "Travel Request ID" in df.columns:
        df["Travel Request ID"] = (
            pd.to_numeric(df["Travel Request ID"], errors="coerce").astype("Int64")
        )

    # ── Status → category ─────────────────────────────────────────────────────
    if "Status" in df.columns:
        df["Status"] = df["Status"].str.strip().astype("category")

    # ── Name: keep text before " MT-PH" ───────────────────────────────────────
    # Raw: "Ibabao Liezl MT-PH,#Liezl.Ibabao@mt.com"  →  "Ibabao Liezl"
    if "Name" in df.columns:
        df["name_clean"] = _strip_mtph(df["Name"])

    # ── Manager (approver): same pattern ──────────────────────────────────────
    if "Manager" in df.columns:
        df["manager_clean"] = _strip_mtph(df["Manager"])

    # ── Department normalisation ───────────────────────────────────────────────
    # "Service Department" → "Service", "Sales Department" → "Sales"
    if "Department" in df.columns:
        df["department_clean"] = (
            df["Department"].str.strip().replace(_DEPT_MAP)
        )

    # ── Birthday: take part before ";" then parse as date ─────────────────────
    # Raw: "12/13/1988;1988-12-12T16:00:00Z"  →  pd.Timestamp("1988-12-13")
    if "Birthday" in df.columns:
        df["birthday_date"] = df["Birthday"].apply(_parse_birthday)

    return df


def _strip_mtph(series: pd.Series) -> pd.Series:
    """Extract the human-readable name by splitting on ' MT-PH'."""
    return (
        series
        .str.split(" MT-PH", n=1, expand=False)
        .str[0]
        .str.strip()
    )


def _parse_birthday(val: object) -> pd.Timestamp:
    """Safely parse the compound birthday field."""
    if pd.isna(val) or str(val).strip() in ("", "nan"):
        return pd.NaT
    try:
        part = str(val).split(";")[0].strip()
        return pd.to_datetime(part, errors="coerce")
    except Exception:
        return pd.NaT


# ---------------------------------------------------------------------------
# Step 3 — Feature engineering
# ---------------------------------------------------------------------------

def _feature_engineer(df: pd.DataFrame) -> pd.DataFrame:
    """
    Derive analytical columns that the dashboard consumes:
      • purpose, trip_start, trip_end, trip_days   ← from "Travel Date/ Purpose"
      • origin, destination                         ← from "Origin to Destination"
      • approval_hours, approval_days               ← turnaround time
      • component_sum, expense_matches              ← data-quality flag
      • is_flight                                   ← travel-mode flag
    """
    # ── Parse "Travel Date/ Purpose" ──────────────────────────────────────────
    if "Travel Date/ Purpose" in df.columns:
        parsed = df["Travel Date/ Purpose"].apply(_parse_travel_date_purpose)
        df["purpose"]    = parsed.str["purpose"]
        df["trip_start"] = pd.to_datetime(parsed.str["trip_start"], errors="coerce")
        df["trip_end"]   = pd.to_datetime(parsed.str["trip_end"],   errors="coerce")
        df["trip_days"]  = pd.to_numeric(parsed.str["trip_days"],   errors="coerce")

        # Fall back: compute trip_days from date span when regex didn't catch it.
        mask = (
            df["trip_days"].isna()
            & df["trip_start"].notna()
            & df["trip_end"].notna()
        )
        df.loc[mask, "trip_days"] = (
            (df.loc[mask, "trip_end"] - df.loc[mask, "trip_start"]).dt.days + 1
        )

    # ── Split "Origin to Destination" ─────────────────────────────────────────
    if "Origin to Destination" in df.columns:
        _na_re = r"(?i)^n/?a$"   # matches "N/a", "n/a", "N/A", "NA"
        split = df["Origin to Destination"].str.split(r"\s+to\s+", n=1, expand=True)
        df["origin"] = (
            split[0].str.strip().replace(_na_re, np.nan, regex=True)
        )
        if 1 in split.columns:
            df["destination"] = (
                split[1].str.strip().replace(_na_re, np.nan, regex=True)
            )
        else:
            df["destination"] = np.nan

    # ── Approval turnaround ───────────────────────────────────────────────────
    # approval_hours is null for Pending requests (no Approve/Reject Time yet).
    if "Submission Time" in df.columns and "Approve/Reject Time" in df.columns:
        delta = df["Approve/Reject Time"] - df["Submission Time"]
        df["approval_hours"] = delta.dt.total_seconds() / 3600
        df["approval_days"]  = (df["approval_hours"] / 24).round(1)

    # ── Expense integrity ─────────────────────────────────────────────────────
    # Flag rows where Transportation + Hotel + Per Diem + Misc ≠ Total Expenses.
    components = ["Transportation Expense", "Hotel Bill", "Per Deim", "MIscellaneous"]
    available  = [c for c in components if c in df.columns]
    if available and "Total Expenses" in df.columns:
        df["component_sum"]    = df[available].sum(axis=1)
        df["expense_matches"]  = df["component_sum"] == df["Total Expenses"]

    # ── Flight flag ───────────────────────────────────────────────────────────
    if "Travel mode / Flight" in df.columns:
        df["is_flight"] = (
            df["Travel mode / Flight"]
            .str.strip()
            .str.lower()
            .str.startswith("air", na=False)
        )

    return df


def _parse_travel_date_purpose(val: object) -> dict:
    """
    Parse the compound 'Travel Date/ Purpose' field into its components.

    Expected format:
        "Customer Meeting / Sales Pitch_06/09~06/10/25 (2 Days)"
         ←─────── purpose ───────────→ ←start→←─end──→ ←days→

    Returns a dict: {purpose, trip_start, trip_end, trip_days}.
    Gracefully returns Nones on any malformed / missing input.
    """
    _empty: dict = {
        "purpose": None, "trip_start": None,
        "trip_end": None, "trip_days": None,
    }

    if pd.isna(val) or str(val).strip() in ("", "nan"):
        return _empty

    val = str(val).strip()
    m   = _TP_RE.match(val)

    if not m:
        # Cannot parse date span; still salvage the purpose text.
        return {**_empty, "purpose": val}

    purpose  = m.group("purpose").strip()
    start_md = m.group("start_mmdd")   # e.g. "06/09"
    end_mdy  = m.group("end_mmddy")    # e.g. "06/10/25"
    days_str = m.group("days")         # e.g. "2" or None

    # Parse trip_end first — it contains the year.
    try:
        trip_end = dateutil_parse(end_mdy, yearfirst=False, dayfirst=False)
    except Exception:
        trip_end = None

    # trip_start: reuse the year from trip_end.
    trip_start = None
    if trip_end is not None:
        year_2d = str(trip_end.year)[2:]          # "25"
        try:
            trip_start = dateutil_parse(
                f"{start_md}/{year_2d}", yearfirst=False, dayfirst=False
            )
            # Edge case: start month > end month means start is in the prior year.
            if trip_start > trip_end:
                trip_start = trip_start.replace(year=trip_start.year - 1)
        except Exception:
            trip_start = None

    trip_days = int(days_str) if days_str else None

    return {
        "purpose":    purpose,
        "trip_start": trip_start,
        "trip_end":   trip_end,
        "trip_days":  trip_days,
    }
