"""
theme.py — Centralised colour palette, Plotly template, and formatting helpers.

Import this module once and use PLOTLY_TEMPLATE as the `template=` argument
in every Plotly call so charts share a consistent look.
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

# ---------------------------------------------------------------------------
# Brand palette
# ---------------------------------------------------------------------------
ACCENT       = "#005BAC"   # Mettler-Toledo primary blue
ACCENT_LIGHT = "#00A3E0"   # secondary blue
APPROVED_CLR = "#2ECC71"   # green  — Approved status
PENDING_CLR  = "#F39C12"   # amber  — Pending status
NEUTRAL      = "#8C9AAB"   # muted slate for empty-state text
BG_LIGHT     = "#F7F9FC"   # page background tint

# Ordered palette for multi-series charts.
CATEGORY_COLORS: list[str] = [
    ACCENT, ACCENT_LIGHT, "#2ECC71", "#F39C12",
    "#E74C3C", "#9B59B6", "#1ABC9C", "#E67E22",
    "#34495E", "#F1C40F",
]

STATUS_COLOR_MAP: dict[str, str] = {
    "Approved": APPROVED_CLR,
    "Pending":  PENDING_CLR,
}

# ---------------------------------------------------------------------------
# Custom Plotly template
# ---------------------------------------------------------------------------
_LAYOUT = go.Layout(
    font=dict(family="Inter, Arial, sans-serif", size=13, color="#2C3E50"),
    paper_bgcolor="white",
    plot_bgcolor=BG_LIGHT,
    colorway=CATEGORY_COLORS,
    title=dict(
        font=dict(size=16, color="#1A252F", family="Inter, Arial, sans-serif"),
        pad=dict(b=10),
    ),
    legend=dict(
        bgcolor="rgba(255,255,255,0.85)",
        bordercolor="#DDE1E7",
        borderwidth=1,
    ),
    margin=dict(t=50, b=40, l=50, r=20),
    xaxis=dict(gridcolor="#EEF1F5", linecolor="#CDD3DA", zerolinecolor="#CDD3DA"),
    yaxis=dict(gridcolor="#EEF1F5", linecolor="#CDD3DA", zerolinecolor="#CDD3DA"),
    hoverlabel=dict(bgcolor="white", bordercolor="#DDE1E7", font_size=13),
)

pio.templates["mt_travel"] = go.layout.Template(layout=_LAYOUT)
PLOTLY_TEMPLATE = "mt_travel"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_php(value: float | int | None) -> str:
    """Format a number as Philippine Peso: 1234567 → '₱1,234,567'."""
    try:
        return f"₱{int(round(float(value))):,}"  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "₱0"


def fmt_pct(value: float | None, decimals: int = 1) -> str:
    """Convert a ratio to a percentage string: 0.876 → '87.6%'."""
    try:
        return f"{float(value) * 100:.{decimals}f}%"  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "0.0%"


def fmt_hours(value: float | None) -> str:
    """Format hours with one decimal place: 2.333 → '2.3 hrs'."""
    try:
        return f"{float(value):.1f} hrs"  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "N/A"
