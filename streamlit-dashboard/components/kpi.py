"""KPI card grid."""
from __future__ import annotations
import streamlit as st
import pandas as pd


def _card(label: str, value: str, color: str, delta: float | None = None) -> str:
    delta_html = ""
    if delta is not None:
        cls = "up" if delta >= 0 else "down"
        arrow = "▲" if delta >= 0 else "▼"
        delta_html = f"<span class='lumen-kpi-delta {cls}'>{arrow} {abs(delta):.1f}%</span>"
    return (
        f"<div class='lumen-kpi'>"
        f"<div class='lumen-kpi-label'>"
        f"<span class='lumen-kpi-dot' style='background:{color};'></span>{label}</div>"
        f"<div class='lumen-kpi-value'>{value}{delta_html}</div>"
        f"</div>"
    )


def kpi_row(df: pd.DataFrame) -> None:
    total_rev = float(df["revenue"].sum()) if len(df) else 0.0
    cols = len(df.columns)
    missing = int(df.isna().sum().sum())

    monthly = df.groupby("month")["revenue"].sum().sort_index() if len(df) else pd.Series(dtype=float)
    delta = None
    if len(monthly) >= 2 and monthly.iloc[-2] > 0:
        delta = (monthly.iloc[-1] - monthly.iloc[-2]) / monthly.iloc[-2] * 100

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1: st.markdown(_card("Total rows", f"{len(df):,}", "#4F46E5"), unsafe_allow_html=True)
    with c2: st.markdown(_card("Columns", str(cols), "#0EA5E9"), unsafe_allow_html=True)
    with c3: st.markdown(_card("Missing values", f"{missing:,}", "#F59E0B"), unsafe_allow_html=True)
    with c4: st.markdown(_card("Revenue", f"${total_rev/1000:,.1f}K", "#22C55E", delta),
                        unsafe_allow_html=True)
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
