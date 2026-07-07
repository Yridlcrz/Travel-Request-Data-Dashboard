"""
app.py — Streamlit entry point for the Travel Request Analytics Dashboard.

Run:
    streamlit run app.py
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st

# ── Page config — MUST be the very first Streamlit call ───────────────────────
st.set_page_config(
    page_title="Travel Request Analytics",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Local modules (imported after page config is safe).
import charts
import kpis
from data_loader import load_data
from theme import fmt_php, fmt_pct, fmt_hours, APPROVED_CLR, PENDING_CLR

# ── Optional: streamlit-aggrid for richer data table ─────────────────────────
try:
    from st_aggrid import AgGrid, GridOptionsBuilder  # type: ignore
    _HAS_AGGRID = True
except ImportError:
    _HAS_AGGRID = False


# ============================================================================
# Sidebar — file upload + filters
# ============================================================================

def _render_sidebar(df_full: pd.DataFrame) -> pd.DataFrame:
    """
    Render all sidebar widgets.
    Returns the filtered DataFrame (subset of df_full).
    """
    with st.sidebar:
        st.header("✈️ Filters")

        # ── File uploader ──────────────────────────────────────────────────────
        # Handled in main() before data load; shown here just for layout order.
        # (Widget already rendered — nothing to do here.)

        st.divider()

        # ── Multiselect helpers ────────────────────────────────────────────────
        def _ms(label: str, col: str, key: str) -> list:
            if col not in df_full.columns:
                return []
            opts = sorted(df_full[col].dropna().astype(str).unique().tolist())
            return st.multiselect(label, opts, default=[], key=key)

        status_sel = _ms("Status",            "Status",               "f_status")
        dept_sel   = _ms("Department",         "department_clean",     "f_dept")
        mode_sel   = _ms("Travel Mode",        "Travel mode / Flight", "f_mode")
        mgr_sel    = _ms("Approver",           "manager_clean",        "f_mgr")
        purp_sel   = _ms("Purpose",            "purpose",              "f_purp")

        # ── Submission date range ──────────────────────────────────────────────
        date_range: tuple[date, date] | None = None
        if "Submission Time" in df_full.columns:
            valid_dates = df_full["Submission Time"].dropna()
            if len(valid_dates) > 0:
                min_d = valid_dates.dt.date.min()
                max_d = valid_dates.dt.date.max()
            else:
                min_d = date.today() - timedelta(days=365)
                max_d = date.today()

            st.markdown("**Submission Date Range**")
            raw_range = st.date_input(
                "date_range",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d,
                key="f_date",
                label_visibility="collapsed",
            )
            # date_input returns a tuple when both ends are selected.
            if isinstance(raw_range, (list, tuple)) and len(raw_range) == 2:
                date_range = (raw_range[0], raw_range[1])

        # ── Expense slider ─────────────────────────────────────────────────────
        expense_range: tuple[int, int] | None = None
        if "Total Expenses" in df_full.columns and len(df_full) > 0:
            min_exp = int(df_full["Total Expenses"].min())
            max_exp = int(df_full["Total Expenses"].max())
            if min_exp == max_exp:
                max_exp = min_exp + 1
            expense_range = st.slider(
                "Total Expense Range (₱)",
                min_value=min_exp,
                max_value=max_exp,
                value=(min_exp, max_exp),
                format="₱%d",
                key="f_expense",
            )

        st.divider()

        # ── Reset button ───────────────────────────────────────────────────────
        if st.button("🔄 Reset Filters", use_container_width=True, key="btn_reset"):
            for k in ["f_status", "f_dept", "f_mode", "f_mgr", "f_purp",
                      "f_date", "f_expense"]:
                st.session_state.pop(k, None)
            st.rerun()

    # ── Apply filters ──────────────────────────────────────────────────────────
    fdf = df_full.copy()

    if status_sel:
        fdf = fdf[fdf["Status"].isin(status_sel)]
    if dept_sel and "department_clean" in fdf.columns:
        fdf = fdf[fdf["department_clean"].isin(dept_sel)]
    if mode_sel and "Travel mode / Flight" in fdf.columns:
        fdf = fdf[fdf["Travel mode / Flight"].isin(mode_sel)]
    if mgr_sel and "manager_clean" in fdf.columns:
        fdf = fdf[fdf["manager_clean"].isin(mgr_sel)]
    if purp_sel and "purpose" in fdf.columns:
        fdf = fdf[fdf["purpose"].isin(purp_sel)]
    if date_range and "Submission Time" in fdf.columns:
        s, e = date_range
        fdf = fdf[
            (fdf["Submission Time"].dt.date >= s) &
            (fdf["Submission Time"].dt.date <= e)
        ]
    if expense_range and "Total Expenses" in fdf.columns:
        lo, hi = expense_range
        fdf = fdf[(fdf["Total Expenses"] >= lo) & (fdf["Total Expenses"] <= hi)]

    # Show live count at the bottom of the sidebar.
    with st.sidebar:
        st.metric(
            "Matching Records",
            len(fdf),
            delta=f"{len(fdf) - len(df_full)} vs all",
            delta_color="off",
        )

    return fdf


# ============================================================================
# KPI row
# ============================================================================

def _render_kpis(df: pd.DataFrame) -> None:
    cols = st.columns(6)

    total = kpis.total_requests(df)
    apv   = kpis.approved_count(df)
    pend  = kpis.pending_count(df)
    spend = kpis.total_spend(df)
    avg_s = kpis.avg_spend(df)
    rate  = kpis.approval_rate(df)
    turna = kpis.avg_approval_hours(df)
    trip  = kpis.avg_trip_days(df)

    with cols[0]:
        st.metric("Total Requests", total,
                  delta=f"{apv} approved / {pend} pending",
                  delta_color="off")
    with cols[1]:
        st.metric("Total Travel Spend", fmt_php(spend))
    with cols[2]:
        st.metric("Avg Spend / Request", fmt_php(avg_s))
    with cols[3]:
        st.metric("Approval Rate", fmt_pct(rate))
    with cols[4]:
        turna_display = fmt_hours(turna) if (turna is not None and not np.isnan(turna)) else "N/A"
        st.metric("Avg Approval Turnaround", turna_display)
    with cols[5]:
        trip_display = f"{trip:.1f} days" if (trip is not None and not np.isnan(trip)) else "N/A"
        st.metric("Avg Trip Length", trip_display)


# ============================================================================
# Tab renderers
# ============================================================================

def _no_data() -> None:
    st.info("No records match the current filters. Adjust the sidebar filters to see data.")


def _php_col(name: str) -> st.column_config.NumberColumn:
    return st.column_config.NumberColumn(name, format="₱%d")


def _date_col(name: str) -> st.column_config.DatetimeColumn:
    return st.column_config.DatetimeColumn(name, format="YYYY-MM-DD")


# ── Tab 1 — Overview ──────────────────────────────────────────────────────────

def _tab_overview(df: pd.DataFrame) -> None:
    if len(df) == 0:
        _no_data(); return

    col_l, col_r = st.columns([3, 2])
    with col_l:
        st.plotly_chart(charts.requests_over_time(df), use_container_width=True)
    with col_r:
        st.plotly_chart(charts.status_donut(df), use_container_width=True)

    col_l2, col_r2 = st.columns([3, 2])
    with col_l2:
        st.plotly_chart(charts.spend_by_department(df), use_container_width=True)
    with col_r2:
        st.plotly_chart(charts.travel_mode_chart(df), use_container_width=True)


# ── Tab 2 — Expense Analysis ──────────────────────────────────────────────────

def _tab_expense(df: pd.DataFrame) -> None:
    if len(df) == 0:
        _no_data(); return

    st.plotly_chart(charts.expense_composition_bar(df), use_container_width=True)

    col_l, col_r = st.columns(2)
    with col_l:
        group_by = st.selectbox(
            "Group box plot by",
            ["department_clean", "purpose"],
            format_func=lambda x: {"department_clean": "Department",
                                   "purpose": "Purpose"}.get(x, x),
            key="exp_group",
        )
        st.plotly_chart(charts.expense_box(df, group_col=group_by),
                        use_container_width=True)

    with col_r:
        st.markdown("**Top 10 Costliest Trips**")
        top_df = charts.top_costliest_trips_table(df)
        if len(top_df) > 0:
            st.dataframe(top_df, use_container_width=True, hide_index=True)
        else:
            st.info("No data.")

    # Expense integrity callout.
    st.divider()
    st.subheader("🔍 Expense Integrity Check")
    if "expense_matches" in df.columns:
        mismatch = df[~df["expense_matches"]]
        if len(mismatch) == 0:
            st.success("All expense components sum correctly to Total Expenses ✔")
        else:
            st.warning(
                f"**{len(mismatch)} row(s)** where Transportation + Hotel + "
                "Per Diem + Misc ≠ Total Expenses:"
            )
            show = [c for c in [
                "Travel Request ID", "Full Name", "Total Expenses",
                "Transportation Expense", "Hotel Bill",
                "Per Deim", "MIscellaneous", "component_sum",
            ] if c in mismatch.columns]
            cfg = {c: _php_col(c) for c in show
                   if c in ["Total Expenses", "Transportation Expense",
                             "Hotel Bill", "Per Deim", "MIscellaneous",
                             "component_sum"]}
            st.dataframe(mismatch[show], use_container_width=True,
                         hide_index=True, column_config=cfg)
    else:
        st.info("Expense integrity column not available.")


# ── Tab 3 — Routes & Travel ───────────────────────────────────────────────────

def _tab_routes(df: pd.DataFrame) -> None:
    if len(df) == 0:
        _no_data(); return

    col_l, col_r = st.columns(2)
    with col_l:
        st.plotly_chart(charts.trips_by_location(df, "destination"),
                        use_container_width=True)
    with col_r:
        st.plotly_chart(charts.trips_by_location(df, "origin"),
                        use_container_width=True)

    col_l2, col_r2 = st.columns(2)
    with col_l2:
        st.plotly_chart(charts.trip_length_histogram(df), use_container_width=True)
    with col_r2:
        st.plotly_chart(charts.baggage_summary_bar(df), use_container_width=True)

    st.caption(
        "ℹ️ Interactive map omitted — reliable geocoding of Philippine cities "
        "requires a paid API key. To add it: geocode `destination` values, "
        "then call `px.scatter_mapbox(...)` with the resulting lat/lon."
    )


# ── Tab 4 — Approvals ────────────────────────────────────────────────────────

def _tab_approvals(df: pd.DataFrame) -> None:
    if len(df) == 0:
        _no_data(); return

    col_l, col_r = st.columns(2)
    with col_l:
        st.plotly_chart(charts.approvals_by_manager(df), use_container_width=True)
    with col_r:
        st.plotly_chart(charts.approval_turnaround_histogram(df),
                        use_container_width=True)

    st.subheader("⏳ Pending Requests")
    pend_df = charts.pending_requests_table(df)
    if len(pend_df) == 0:
        st.success("No pending requests — all caught up! ✔")
    else:
        cfg: dict = {}
        if "Total Expenses" in pend_df.columns:
            cfg["Total Expenses"] = _php_col("Total Expenses")
        if "Submission Time" in pend_df.columns:
            cfg["Submission Time"] = _date_col("Submission Time")
        st.dataframe(pend_df, use_container_width=True,
                     hide_index=True, column_config=cfg)


# ── Tab 5 — Data Explorer ────────────────────────────────────────────────────

def _tab_explorer(df: pd.DataFrame) -> None:
    if len(df) == 0:
        _no_data(); return

    # Column picker — default to a useful subset.
    all_cols     = list(df.columns)
    default_cols = [c for c in [
        "Travel Request ID", "Full Name", "department_clean", "Status",
        "purpose", "trip_start", "trip_end", "trip_days",
        "Total Expenses", "manager_clean", "Submission Time",
    ] if c in all_cols]

    selected = st.multiselect(
        "Visible columns", all_cols, default=default_cols, key="explorer_cols"
    )
    if not selected:
        selected = all_cols

    view = df[selected].copy()

    _money = ["Total Expenses", "Transportation Expense",
              "Hotel Bill", "Per Deim", "MIscellaneous", "component_sum"]
    _dates = ["Submission Time", "Approve/Reject Time",
              "trip_start", "trip_end", "Depart Date", "Return Date"]

    if _HAS_AGGRID:
        gb = GridOptionsBuilder.from_dataframe(view)
        gb.configure_pagination(paginationAutoPageSize=True)
        gb.configure_side_bar()
        gb.configure_default_column(filterable=True, sortable=True, resizable=True)
        AgGrid(view, gridOptions=gb.build(), use_container_width=True)
    else:
        cfg = {}
        for c in _money:
            if c in view.columns:
                cfg[c] = _php_col(c)
        for c in _dates:
            if c in view.columns:
                cfg[c] = _date_col(c)
        st.dataframe(view, use_container_width=True,
                     hide_index=True, column_config=cfg)

    # CSV download.
    csv_bytes = view.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        label="⬇️ Download filtered data as CSV",
        data=csv_bytes,
        file_name="travel_requests_filtered.csv",
        mime="text/csv",
    )


# ============================================================================
# Main
# ============================================================================

def main() -> None:
    # ── File uploader (sidebar — before data load so cache key is ready) ──────
    with st.sidebar:
        uploaded = st.file_uploader(
            "📂 Upload newer Excel export",
            type=["xlsx"],
            help="Drop a Travel_Request_List export here to override the bundled sample.",
        )

    # ── Load (or reload) data ─────────────────────────────────────────────────
    file_bytes = uploaded.getvalue() if uploaded is not None else None
    df_full    = load_data(file_bytes)

    # ── Page header ───────────────────────────────────────────────────────────
    st.title("✈️ Travel Request Analytics Dashboard")

    if "Submission Time" in df_full.columns and df_full["Submission Time"].notna().any():
        min_dt = df_full["Submission Time"].min().strftime("%Y-%m-%d")
        max_dt = df_full["Submission Time"].max().strftime("%Y-%m-%d")
        st.caption(
            f"**{len(df_full)} total requests** · "
            f"Submissions from **{min_dt}** to **{max_dt}**"
        )

    # ── Sidebar filters → filtered df ─────────────────────────────────────────
    df = _render_sidebar(df_full)

    st.divider()

    # ── KPI row ───────────────────────────────────────────────────────────────
    _render_kpis(df)

    st.divider()

    # ── Tabs ──────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview",
        "💰 Expense Analysis",
        "🗺️ Routes & Travel",
        "✅ Approvals",
        "🔎 Data Explorer",
    ])

    with tab1:
        _tab_overview(df)
    with tab2:
        _tab_expense(df)
    with tab3:
        _tab_routes(df)
    with tab4:
        _tab_approvals(df)
    with tab5:
        _tab_explorer(df)


if __name__ == "__main__":
    main()
