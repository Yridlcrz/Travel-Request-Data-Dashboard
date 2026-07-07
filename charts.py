"""
charts.py — Every Plotly chart as a standalone function.

Conventions:
  • Each function receives a (possibly filtered) DataFrame and returns a Figure.
  • _empty_fig(msg) is returned whenever the data is insufficient — never crash.
  • All figures use PLOTLY_TEMPLATE for a consistent look.
  • use_container_width=True is set by the caller (app.py), not here.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from theme import (
    ACCENT, ACCENT_LIGHT, APPROVED_CLR, PENDING_CLR, NEUTRAL,
    STATUS_COLOR_MAP, PLOTLY_TEMPLATE, fmt_php,
)


# ---------------------------------------------------------------------------
# Internal utilities
# ---------------------------------------------------------------------------

def _empty_fig(msg: str = "No data available") -> go.Figure:
    """Blank figure with a centred annotation — shown when df is empty."""
    fig = go.Figure()
    fig.add_annotation(
        text=msg, xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font=dict(size=15, color=NEUTRAL),
    )
    fig.update_layout(template=PLOTLY_TEMPLATE, height=300)
    return fig


def _ok(df: pd.DataFrame, *cols: str) -> bool:
    """True when df is non-empty and all required columns exist."""
    return len(df) > 0 and all(c in df.columns for c in cols)


# ---------------------------------------------------------------------------
# Tab 1 — Overview
# ---------------------------------------------------------------------------

def requests_over_time(df: pd.DataFrame) -> go.Figure:
    """Weekly bar chart of travel request submissions."""
    if not _ok(df, "Submission Time"):
        return _empty_fig("No submission-date data")

    tmp = (
        df.dropna(subset=["Submission Time"])
        .set_index("Submission Time")
        .resample("W")
        .size()
        .reset_index(name="Requests")
    )
    tmp.columns = ["Week", "Requests"]

    if len(tmp) == 0:
        return _empty_fig()

    fig = px.bar(
        tmp, x="Week", y="Requests",
        title="Travel Requests Over Time (Weekly)",
        labels={"Week": "Submission Week", "Requests": "# Requests"},
        color_discrete_sequence=[ACCENT],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        hovertemplate="Week of %{x|%b %d, %Y}<br>Requests: %{y}<extra></extra>"
    )
    fig.update_layout(bargap=0.25)
    return fig


def status_donut(df: pd.DataFrame) -> go.Figure:
    """Approved vs Pending donut chart."""
    if not _ok(df, "Status"):
        return _empty_fig()

    counts = df["Status"].value_counts().reset_index()
    counts.columns = ["Status", "Count"]

    fig = px.pie(
        counts, names="Status", values="Count",
        title="Request Status",
        hole=0.55,
        color="Status",
        color_discrete_map=STATUS_COLOR_MAP,
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        textinfo="percent+label",
        hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
    )
    return fig


def spend_by_department(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar — total spend per department."""
    if not _ok(df, "department_clean", "Total Expenses"):
        return _empty_fig()

    grp = (
        df.groupby("department_clean", observed=True)["Total Expenses"]
        .sum()
        .sort_values()
        .reset_index()
    )
    grp.columns = ["Department", "Total Expenses"]
    grp["Label"] = grp["Total Expenses"].apply(fmt_php)

    fig = px.bar(
        grp, y="Department", x="Total Expenses",
        orientation="h",
        title="Total Spend by Department",
        labels={"Total Expenses": "Total Spend (PHP)", "Department": ""},
        text="Label",
        color_discrete_sequence=[ACCENT],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="%{y}<br>%{text}<extra></extra>",
    )
    fig.update_layout(xaxis_tickformat=",")
    return fig


def travel_mode_chart(df: pd.DataFrame) -> go.Figure:
    """Travel mode distribution donut."""
    if not _ok(df, "Travel mode / Flight"):
        return _empty_fig()

    counts = df["Travel mode / Flight"].value_counts().reset_index()
    counts.columns = ["Mode", "Count"]

    fig = px.pie(
        counts, names="Mode", values="Count",
        title="Travel Mode Distribution",
        hole=0.5,
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        textinfo="percent+label",
        hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
    )
    return fig


# ---------------------------------------------------------------------------
# Tab 2 — Expense Analysis
# ---------------------------------------------------------------------------

def expense_composition_bar(df: pd.DataFrame) -> go.Figure:
    """Stacked bar — expense components (Transport/Hotel/PerDiem/Misc) per department."""
    components: dict[str, str] = {
        "Transportation": "Transportation Expense",
        "Hotel":          "Hotel Bill",
        "Per Diem":       "Per Deim",
        "Miscellaneous":  "MIscellaneous",
    }
    needed = ["department_clean"] + list(components.values())
    if not _ok(df, *needed):
        return _empty_fig()

    grp = (
        df.groupby("department_clean", observed=True)[list(components.values())]
        .sum()
        .reset_index()
    )
    grp.columns = ["Department"] + list(components.keys())

    colors = [ACCENT, ACCENT_LIGHT, APPROVED_CLR, PENDING_CLR]
    fig = go.Figure()
    for (label, _), color in zip(components.items(), colors):
        fig.add_trace(go.Bar(
            name=label,
            x=grp["Department"],
            y=grp[label],
            marker_color=color,
            hovertemplate=f"<b>%{{x}}</b><br>{label}: ₱%{{y:,}}<extra></extra>",
        ))

    fig.update_layout(
        barmode="stack",
        title="Expense Composition by Department",
        xaxis_title="Department",
        yaxis_title="Amount (PHP)",
        yaxis_tickformat=",",
        template=PLOTLY_TEMPLATE,
    )
    return fig


def expense_box(df: pd.DataFrame, group_col: str = "department_clean") -> go.Figure:
    """Box plot of Total Expenses grouped by department or purpose."""
    if not _ok(df, group_col, "Total Expenses"):
        return _empty_fig()

    label_map = {"department_clean": "Department", "purpose": "Purpose"}
    label = label_map.get(group_col, group_col)

    # Filter out rows with null group to avoid ugly 'None' category.
    plot_df = df.dropna(subset=[group_col])
    if len(plot_df) == 0:
        return _empty_fig()

    fig = px.box(
        plot_df, x=group_col, y="Total Expenses",
        title=f"Expense Distribution by {label}",
        labels={"Total Expenses": "Amount (PHP)", group_col: label},
        color=group_col,
        template=PLOTLY_TEMPLATE,
    )
    fig.update_layout(showlegend=False, yaxis_tickformat=",")
    return fig


def top_costliest_trips_table(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Return the top-N costliest trips as a display-ready DataFrame."""
    if not _ok(df, "Total Expenses"):
        return pd.DataFrame()

    display_cols = [
        c for c in [
            "Travel Request ID", "Full Name", "purpose",
            "Origin to Destination", "Total Expenses",
            "trip_start", "trip_end",
        ] if c in df.columns
    ]
    top = df.nlargest(n, "Total Expenses")[display_cols].copy()
    # Format money as string for readability in the table widget.
    if "Total Expenses" in top.columns:
        top["Total Expenses"] = top["Total Expenses"].apply(fmt_php)
    return top.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Tab 3 — Routes & Travel
# ---------------------------------------------------------------------------

def trips_by_location(df: pd.DataFrame, col: str = "destination") -> go.Figure:
    """Horizontal bar of trip counts by origin or destination city."""
    label = col.capitalize()
    if not _ok(df, col):
        return _empty_fig(f"No {label} data")

    counts = (
        df[col].dropna()
        .value_counts()
        .reset_index()
    )
    counts.columns = [label, "Trips"]

    if len(counts) == 0:
        return _empty_fig(f"No {label} data after filtering")

    fig = px.bar(
        counts, y=label, x="Trips",
        orientation="h",
        title=f"Trips by {label}",
        labels={"Trips": "# Trips", label: ""},
        color_discrete_sequence=[ACCENT],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(hovertemplate="%{y}: %{x} trip(s)<extra></extra>")
    return fig


def trip_length_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of trip lengths in calendar days."""
    if not _ok(df, "trip_days"):
        return _empty_fig()

    vals = df["trip_days"].dropna()
    if len(vals) == 0:
        return _empty_fig("No trip-length data in current selection")

    fig = px.histogram(
        df.dropna(subset=["trip_days"]),
        x="trip_days",
        title="Trip Length Distribution",
        labels={"trip_days": "Duration (Days)", "count": "# Trips"},
        nbins=max(int(vals.max()), 5),
        color_discrete_sequence=[ACCENT],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(hovertemplate="Duration: %{x} day(s)<br>Trips: %{y}<extra></extra>")
    fig.update_layout(bargap=0.1)
    return fig


def baggage_summary_bar(df: pd.DataFrame) -> go.Figure:
    """Average depart/return baggage allowance for flight rows."""
    if "is_flight" not in df.columns:
        return _empty_fig("No flight flag column")

    flight_df = df[df["is_flight"]]
    if len(flight_df) == 0:
        return _empty_fig("No flight trips in current selection")

    bag_cols = {
        "Depart": "Depart Baggage Allowance (kgs):",
        "Return": "Return Baggage Allowance (kgs):",
    }
    available = {k: v for k, v in bag_cols.items() if v in flight_df.columns}
    if not available:
        return _empty_fig("No baggage allowance data in sheet")

    rows = []
    for leg_label, col in available.items():
        mean_val = pd.to_numeric(flight_df[col], errors="coerce").mean()
        if not np.isnan(mean_val):
            rows.append({"Flight Leg": leg_label, "Avg (kgs)": round(mean_val, 1)})

    if not rows:
        return _empty_fig("All baggage values are null")

    means_df = pd.DataFrame(rows)
    fig = px.bar(
        means_df, x="Flight Leg", y="Avg (kgs)",
        title="Average Baggage Allowance — Flight Trips",
        labels={"Avg (kgs)": "Avg Allowance (kgs)", "Flight Leg": ""},
        text="Avg (kgs)",
        color_discrete_sequence=[ACCENT_LIGHT],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(texttemplate="%{text} kgs", textposition="outside")
    return fig


# ---------------------------------------------------------------------------
# Tab 4 — Approvals
# ---------------------------------------------------------------------------

def approvals_by_manager(df: pd.DataFrame) -> go.Figure:
    """Grouped bar — requests per approver, coloured by status."""
    if not _ok(df, "manager_clean", "Status"):
        return _empty_fig()

    grp = (
        df.groupby(["manager_clean", "Status"], observed=True)
        .size()
        .reset_index(name="Count")
    )

    fig = px.bar(
        grp, x="manager_clean", y="Count", color="Status",
        barmode="group",
        title="Requests per Approver",
        labels={"manager_clean": "Approver", "Count": "# Requests", "Status": ""},
        color_discrete_map=STATUS_COLOR_MAP,
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y}<extra></extra>"
    )
    return fig


def approval_turnaround_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of hours from submission to approval (Approved rows only)."""
    if not _ok(df, "approval_hours", "Status"):
        return _empty_fig()

    vals = df.loc[df["Status"] == "Approved", "approval_hours"].dropna()
    if len(vals) == 0:
        return _empty_fig("No approved requests with turnaround data")

    fig = px.histogram(
        vals, x=vals,
        title="Approval Turnaround — Approved Requests",
        labels={"x": "Hours to Approval", "count": "# Requests"},
        nbins=max(len(vals), 5),
        color_discrete_sequence=[APPROVED_CLR],
        template=PLOTLY_TEMPLATE,
    )
    fig.update_traces(
        hovertemplate="~%{x:.0f} hrs<br>Requests: %{y}<extra></extra>"
    )
    return fig


def pending_requests_table(df: pd.DataFrame) -> pd.DataFrame:
    """Return Pending requests with an 'Age (days)' column."""
    if "Status" not in df.columns:
        return pd.DataFrame()

    pending = df[df["Status"] == "Pending"].copy()
    if len(pending) == 0:
        return pd.DataFrame()

    if "Submission Time" in pending.columns:
        now = pd.Timestamp.now()
        pending["Age (days)"] = (
            (now - pending["Submission Time"])
            .dt.days
            .fillna(0)
            .astype(int)
        )

    cols = [
        c for c in [
            "Travel Request ID", "Full Name", "department_clean",
            "purpose", "Submission Time", "Age (days)", "Total Expenses",
        ] if c in pending.columns
    ]
    return pending[cols].sort_values("Age (days)", ascending=False).reset_index(drop=True)
