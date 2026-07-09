"""
6_Live_Stream.py
================
Lumen Analytics — Real-Time Live Transaction Stream
====================================================
Connects to the FastAPI WebSocket endpoint (ws://localhost:8000/ws/transactions)
and displays:

  1. 📈 Live Revenue Ticker     — latest transaction revenue with delta
  2. 📊 Rolling Plotly Chart   — last 60 transactions as a live line chart
  3. 🧾 Recent Transactions    — live scrolling table (last 20 rows)

Implementation notes
--------------------
* Uses a background thread (websocket-client) to receive WS messages and
  store them in st.session_state — no full page re-run per event.
* Selective re-renders via st.empty() placeholders so only the data
  widgets refresh, keeping the rest of the UI stable.
* Falls back to synthetic local data generation when the WebSocket is
  unavailable (backend not running, etc.) so the page is always functional.
* Refresh cadence: every 2 s (matching backend publish interval).
"""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections import deque
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.sidebar import render_sidebar
from components.topbar import render_topbar

log = logging.getLogger("lumen.live_stream")

# ── constants ──────────────────────────────────────────────────────────────
WS_URL      = "ws://localhost:8000/ws/transactions"
MAX_POINTS  = 60    # rolling window for the chart
TABLE_ROWS  = 20    # rows in the recent-transactions table
REFRESH_HZ  = 2.0   # seconds between Streamlit re-renders

# ── page config ────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Lumen — Live Stream",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

try:
    with open("assets/styles.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
except FileNotFoundError:
    pass

# ── auth guard (mirrors app.py) ────────────────────────────────────────────
if "user" not in st.session_state:
    st.warning("Please sign in from the main page first.")
    st.stop()

# ── session state init ─────────────────────────────────────────────────────
if "live_events" not in st.session_state:
    st.session_state.live_events: deque[dict] = deque(maxlen=MAX_POINTS)
if "ws_thread_started" not in st.session_state:
    st.session_state.ws_thread_started = False
if "ws_connected" not in st.session_state:
    st.session_state.ws_connected = False
if "total_received" not in st.session_state:
    st.session_state.total_received = 0

# ── WebSocket background thread ─────────────────────────────────────────────

def _fallback_generator(events: deque[dict], state: dict) -> None:
    """
    Generates synthetic transactions locally if the WS backend is down.
    Mirrors the data schema from redis_publisher.py.
    """
    _REGIONS  = [
        "Mumbai, Maharashtra", "Bengaluru, Karnataka", "Chennai, Tamil Nadu", "Ahmedabad, Gujarat", "New Delhi, Delhi", 
        "Kolkata, West Bengal", "Lucknow, Uttar Pradesh", "Hyderabad, Telangana", "Jaipur, Rajasthan", "Amritsar, Punjab", 
        "Kochi, Kerala", "Bhopal, Madhya Pradesh"
    ]
    _PRODUCTS = [
        ("Reliance Industries", "Energy", 2500),
        ("TCS", "Technology", 3800),
        ("HDFC Bank", "Finance", 1600),
        ("Infosys", "Technology", 1450),
        ("ICICI Bank", "Finance", 1100),
        ("SBI", "Finance", 800),
        ("Bharti Airtel", "Telecom", 1300),
        ("ITC Limited", "FMCG", 430),
        ("L&T", "Engineering", 3500),
        ("HUL", "FMCG", 2400),
    ]
    _SEGMENTS  = ["Enterprise", "Mid-Market", "SMB"]
    _SEG_MULT  = {"Enterprise": 1.6, "Mid-Market": 1.0, "SMB": 0.55}
    _REG_MULT  = {
        "Mumbai, Maharashtra": 1.4,
        "Bengaluru, Karnataka": 1.3,
        "Chennai, Tamil Nadu": 1.25,
        "Ahmedabad, Gujarat": 1.2,
        "New Delhi, Delhi": 1.5,
        "Kolkata, West Bengal": 1.0,
        "Lucknow, Uttar Pradesh": 1.1,
        "Hyderabad, Telangana": 1.2,
        "Jaipur, Rajasthan": 0.85,
        "Amritsar, Punjab": 1.3,
        "Kochi, Kerala": 1.1,
        "Bhopal, Madhya Pradesh": 0.9,
    }
    counter    = 99_000

    while True:
        counter += 1
        region          = random.choice(_REGIONS)
        product, cat, p = random.choice(_PRODUCTS)
        segment         = random.choice(_SEGMENTS)
        units           = max(1, int((1 + random.random() * 12) * _REG_MULT[region]))
        revenue         = int(units * p * (0.85 + random.random() * 0.4) * _SEG_MULT[segment])
        cost            = int(revenue * (0.45 + random.random() * 0.15))
        tx = {
            "id":               counter,
            "timestamp":        datetime.now(timezone.utc).isoformat(),
            "date":             datetime.now().strftime("%Y-%m-%d"),
            "region":           region,
            "product":          product,
            "category":         cat,
            "customer_segment": segment,
            "units":            units,
            "revenue":          revenue,
            "cost":             cost,
            "profit":           revenue - cost,
            "source":           "fallback",
        }
        events.append(tx)
        state["total"] += 1
        time.sleep(REFRESH_HZ)


def _ws_thread(events: deque[dict], state: dict) -> None:
    """Background daemon that connects to the FastAPI WS and populates *events*."""
    try:
        import websocket  # websocket-client package

        def on_message(ws_app, raw: str) -> None:
            try:
                data = json.loads(raw)
                if data.get("type") == "ping":
                    return                          # ignore keep-alive frames
                events.append(data)
                state["total"] += 1
                state["connected"] = True
            except Exception as exc:
                log.warning("WS parse error: %s", exc)

        def on_error(ws_app, error) -> None:
            log.warning("WS error: %s", error)
            state["connected"] = False

        def on_close(ws_app, close_status_code, close_msg) -> None:
            state["connected"] = False
            log.info("WS closed — switching to local fallback")
            # fall through to fallback after connection drops
            _fallback_generator(events, state)

        def on_open(ws_app) -> None:
            state["connected"] = True
            log.info("WS connected to %s", WS_URL)

        ws_app = websocket.WebSocketApp(
            WS_URL,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )
        ws_app.run_forever(ping_interval=30, ping_timeout=10)

    except ImportError:
        log.warning("websocket-client not installed — using local fallback")
        _fallback_generator(events, state)
    except Exception as exc:
        log.warning("WS thread crashed (%s) — using local fallback", exc)
        _fallback_generator(events, state)


def _ensure_ws_thread() -> None:
    """Start the WebSocket background thread once per session."""
    if "ws_state" not in st.session_state:
        st.session_state.ws_state = {"connected": False, "total": 0}

    if not st.session_state.ws_thread_started:
        t = threading.Thread(
            target=_ws_thread,
            args=(st.session_state.live_events, st.session_state.ws_state),
            daemon=True,
        )
        t.start()
        st.session_state.ws_thread_started = True


# ── helpers ────────────────────────────────────────────────────────────────

def _events_to_df(events: deque[dict]) -> pd.DataFrame:
    if not events:
        return pd.DataFrame()
    df = pd.DataFrame(list(events))
    for col in ("revenue", "cost", "profit", "units"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    return df


def _revenue_ticker_fig(current: float, previous: float) -> go.Figure:
    """Minimal gauge-style indicator for the revenue ticker."""
    delta = current - previous
    fig = go.Figure(go.Indicator(
        mode="number+delta",
        value=current,
        delta={
            "reference":  previous,
            "valueformat": ",.0f",
            "increasing":  {"color": "#22C55E"},
            "decreasing":  {"color": "#EF4444"},
            "font":        {"size": 24},
        },
        number={
            "prefix":     "$",
            "valueformat": ",.0f",
            "font":        {"size": 56, "color": "#4F46E5"},
        },
        title={"text": "Latest Transaction Revenue", "font": {"size": 16, "color": "#94A3B8"}},
    ))
    fig.update_layout(
        height=180,
        margin=dict(l=20, r=20, t=30, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _rolling_chart_fig(df: pd.DataFrame) -> go.Figure:
    """Area chart of the last MAX_POINTS transactions."""
    fig = go.Figure()
    if df.empty or "revenue" not in df.columns:
        fig.add_annotation(text="Waiting for data…", showarrow=False,
                           font=dict(size=14, color="#94A3B8"))
    else:
        x = df["timestamp"] if "timestamp" in df.columns else df.index
        fig.add_trace(go.Scatter(
            x=x,
            y=df["revenue"],
            mode="lines",
            fill="tozeroy",
            line=dict(color="#4F46E5", width=2.5),
            fillcolor="rgba(79, 70, 229, 0.15)",
            name="Revenue",
        ))
        # Overlay profit
        if "profit" in df.columns:
            fig.add_trace(go.Scatter(
                x=x,
                y=df["profit"],
                mode="lines",
                line=dict(color="#22C55E", width=1.5, dash="dot"),
                name="Profit",
            ))

    fig.update_layout(
        height=340,
        margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.25),
        xaxis=dict(showgrid=False, zeroline=False),
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)", zeroline=False,
                   tickprefix="$", tickformat=",.0f"),
        uirevision="live_chart",   # prevent zoom-reset on update
    )
    return fig


def _region_bar_fig(df: pd.DataFrame) -> go.Figure:
    """Live revenue by region bar chart."""
    fig = go.Figure()
    if not df.empty and "region" in df.columns and "revenue" in df.columns:
        by_region = (
            df.groupby("region", as_index=False)["revenue"]
            .sum()
            .sort_values("revenue", ascending=False)
        )
        fig.add_trace(go.Bar(
            x=by_region["region"],
            y=by_region["revenue"],
            marker_color=["#4F46E5", "#0EA5E9", "#22C55E", "#F59E0B"],
            marker_line_width=0,
        ))
    fig.update_layout(
        height=280,
        margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="rgba(148,163,184,0.1)", tickprefix="$", tickformat=",.0f"),
        showlegend=False,
        uirevision="region_bar",
    )
    return fig


# ── shell / layout ─────────────────────────────────────────────────────────
render_sidebar()
render_topbar(title="⚡ Live Stream", subtitle="Real-time transaction feed via WebSocket")

_ensure_ws_thread()

# ── status banner ──────────────────────────────────────────────────────────
status_banner = st.empty()

# ── KPI row placeholders ───────────────────────────────────────────────────
ticker_col, kpi1_col, kpi2_col, kpi3_col = st.columns([3, 1, 1, 1], gap="large")
ticker_placeholder = ticker_col.empty()
kpi1_placeholder   = kpi1_col.empty()
kpi2_placeholder   = kpi2_col.empty()
kpi3_placeholder   = kpi3_col.empty()

st.markdown("---")

# ── charts placeholders ────────────────────────────────────────────────────
chart_col, region_col = st.columns([3, 2], gap="large")
with chart_col:
    st.markdown("##### 📈 Live Revenue — Rolling Window (last 60 transactions)")
    rolling_chart_placeholder = st.empty()
with region_col:
    st.markdown("##### 🌍 Revenue by Region (live session)")
    region_chart_placeholder = st.empty()

st.markdown("---")

# ── recent transactions table ──────────────────────────────────────────────
st.markdown("##### 🧾 Recent Transactions")
table_placeholder = st.empty()

st.markdown("---")
footer_placeholder = st.empty()

# ── main refresh loop ──────────────────────────────────────────────────────
_prev_revenue: float = 0.0

# Give the background thread a moment to connect before first render
time.sleep(0.5)

while True:
    events = st.session_state.live_events
    df     = _events_to_df(events)
    # Use thread-safe state container
    ws_state = st.session_state.get("ws_state", {"connected": False, "total": 0})
    total     = ws_state["total"]
    connected = ws_state["connected"]

    # ── status banner ───────────────────────────────────────────────────
    if connected:
        status_banner.success(
            f"🟢 **Live** — connected to `{WS_URL}` · "
            f"{total:,} events received this session",
            icon="⚡",
        )
    else:
        status_banner.info(
            f"🟡 **Fallback mode** — backend WebSocket not reachable. "
            f"Streaming synthetic data locally · {total:,} events generated",
            icon="📡",
        )

    # ── revenue ticker ──────────────────────────────────────────────────
    current_rev = float(df["revenue"].iloc[-1]) if not df.empty and "revenue" in df.columns else 0.0
    ticker_placeholder.plotly_chart(
        _revenue_ticker_fig(current_rev, _prev_revenue),
        use_container_width=True,
        key=f"live_revenue_ticker_{time.time_ns()}"
    )
    _prev_revenue = current_rev

    # ── small KPI cards ─────────────────────────────────────────────────
    if not df.empty:
        session_revenue = int(df["revenue"].sum())
        session_profit  = int(df["profit"].sum()) if "profit" in df.columns else 0
        avg_rev         = int(df["revenue"].mean())

        kpi1_placeholder.metric("💰 Session Revenue",  f"₹{session_revenue:,}")
        kpi2_placeholder.metric("📦 Session Profit",   f"₹{session_profit:,}")
        kpi3_placeholder.metric("📊 Avg Transaction",  f"₹{avg_rev:,}")
    else:
        kpi1_placeholder.info("Waiting…")
        kpi2_placeholder.info("Waiting…")
        kpi3_placeholder.info("Waiting…")

    # ── rolling chart ───────────────────────────────────────────────────
    rolling_chart_placeholder.plotly_chart(
        _rolling_chart_fig(df),
        use_container_width=True,
        key=f"live_rolling_chart_{time.time_ns()}"
    )

    # ── region bar chart ────────────────────────────────────────────────
    region_chart_placeholder.plotly_chart(
        _region_bar_fig(df),
        use_container_width=True,
        key=f"live_region_chart_{time.time_ns()}"
    )

    # ── recent transactions table ───────────────────────────────────────
    if not df.empty:
        display_cols = [
            c for c in ["id", "timestamp", "region", "product",
                         "customer_segment", "units", "revenue", "profit", "source"]
            if c in df.columns
        ]
        table_placeholder.dataframe(
            df[display_cols].tail(TABLE_ROWS).sort_index(ascending=False),
            use_container_width=True,
            hide_index=True,
            height=320,
            key="live_data_table"
        )
    else:
        table_placeholder.info("No transactions yet — stream is starting…")

    # ── footer ──────────────────────────────────────────────────────────
    footer_placeholder.caption(
        f"Last updated: {datetime.now().strftime('%H:%M:%S')} · "
        f"Refresh cadence: {REFRESH_HZ}s · "
        f"Rolling window: {MAX_POINTS} transactions"
    )

    time.sleep(REFRESH_HZ)
