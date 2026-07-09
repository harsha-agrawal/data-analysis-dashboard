"""
7_Ask_Data.py
==============
Lumen Analytics — Ask your data anything
========================================
A conversational interface for querying the sales database using natural language.

Features:
- NLP input box with suggestions.
- Auto-charting based on result shape.
- 3 AI-generated insights per query.
- Query history for quick re-run.
- Data table with CSV export.
"""
from __future__ import annotations

import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from components.sidebar import render_sidebar
from components.topbar import render_topbar
from utils.data_loader import load_default_data

# --- Page Config ---
st.set_page_config(
    page_title="Lumen — Ask Data",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject custom CSS
try:
    with open("assets/styles.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
except:
    pass

# --- Session State ---
if "query_history" not in st.session_state:
    st.session_state.query_history = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None

# --- API Config ---
try:
    API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
except:
    API_BASE = "http://localhost:8000"

# --- Helpers ---
def fetch_nlp_query(question: str):
    token = st.session_state.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        resp = requests.post(
            f"{API_BASE}/nlp/query", 
            json={"question": question}, 
            headers=headers,
            timeout=30
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        st.error(f"Error connecting to NLP service: {e}")
        return None

def fetch_suggestions():
    try:
        resp = requests.get(f"{API_BASE}/nlp/suggestions", timeout=5)
        resp.raise_for_status()
        return resp.json().get("suggestions", [])
    except:
        return [
            "Show total revenue by region",
            "Top 5 products by revenue",
            "Monthly profit trend",
            "Revenue by category last 30 days"
        ]

# --- Sidebar & Topbar ---
render_sidebar()
render_topbar("Ask Data", "Conversational analytics engine")

# --- UI Layout ---

# 1. Search Box
st.markdown("### 🔍 Ask your data anything")
col1, col2 = st.columns([5, 1])
with col1:
    user_input = st.text_input("What would you like to know?", placeholder="e.g. 'Show revenue by region last 3 months'", label_visibility="collapsed")
with col2:
    submit = st.button("Ask", type="primary", use_container_width=True)

# 2. Suggestions
suggestions = fetch_suggestions()
st.markdown("**Try these:**")
s_cols = st.columns(len(suggestions[:4]))
for i, s in enumerate(suggestions[:4]):
    if s_cols[i].button(s, key=f"s_{i}", use_container_width=True):
        user_input = s
        submit = True

# 3. Process Query
if submit and user_input:
    with st.spinner("Analyzing data..."):
        result = fetch_nlp_query(user_input)
        if result and result.get("is_valid"):
            st.session_state.last_result = result
            if user_input not in st.session_state.query_history:
                st.session_state.query_history.insert(0, user_input)
                st.session_state.query_history = st.session_state.query_history[:5]
        elif result:
            st.error(f"Sorry, I couldn't understand that query. {result.get('explanation', '')}")

# 4. Display Results
if st.session_state.last_result:
    res = st.session_state.last_result
    data = pd.DataFrame(res["data"])
    chart_type = res["chart_type"]
    chart_config = res["chart_config"]
    insights = res["insights"]

    st.markdown(f"> **Result:** {res['explanation']}")
    
    st.markdown("---")
    
    # Insights & Chart Split
    left, right = st.columns([2, 1])
    
    with left:
        st.markdown("##### 📊 Visualization")
        if data.empty:
            st.info("No data found for this query.")
        else:
            if chart_type == "bar":
                fig = px.bar(data, x=chart_config["x"], y=chart_config["y"], title=chart_config["title"],
                             color_discrete_sequence=["#4F46E5"])
                fig.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
            
            elif chart_type == "line":
                fig = px.line(data, x=chart_config["x"], y=chart_config["y"], title=chart_config["title"],
                              line_shape="spline", markers=True)
                fig.update_traces(line_color="#4F46E5")
                fig.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
            
            elif chart_type == "pie":
                fig = px.pie(data, names=chart_config["x"], values=chart_config["y"], title=chart_config["title"],
                             hole=0.4, color_discrete_sequence=px.colors.qualitative.Pastel)
                fig.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
            
            elif chart_type == "metric":
                val = data[chart_config["y"]].iloc[0]
                st.metric(chart_config["title"], f"${val:,.0f}")
            
            else:
                st.dataframe(data, use_container_width=True)

    with right:
        st.markdown("##### 🤖 AI Insights")
        for insight in insights:
            st.markdown(f"""
                <div style="padding:12px; border-radius:8px; background-color:#F8FAFC; border:1px solid #E2E8F0; margin-bottom:10px; font-size:0.9rem;">
                    {insight}
                </div>
            """, unsafe_allow_html=True)

    # Data Table
    with st.expander("📋 View Data Table", expanded=False):
        st.dataframe(data, use_container_width=True, hide_index=True)
        csv = data.to_csv(index=False).encode('utf-8')
        st.download_button("⬇ Download CSV", csv, "query_result.csv", "text/csv")

    # Query Plan
    with st.expander("🛠 Query Plan (Technical Details)", expanded=False):
        st.json(res["plan"])

# 5. History
if st.session_state.query_history:
    st.markdown("---")
    st.markdown("##### 🕒 Recent Queries")
    for h in st.session_state.query_history:
        if st.button(f"↩ {h}", key=f"h_{h}"):
            # Re-run logic
            with st.spinner("Analyzing data..."):
                result = fetch_nlp_query(h)
                if result and result.get("is_valid"):
                    st.session_state.last_result = result
                    st.rerun()
