"""
4_ML_Insights.py
================
Lumen Analytics — AutoML & Advanced Insights
============================================
Interactive machine learning dashboard. Supports:
- AutoML training (RF, XGBoost, Ridge)
- Target selection & Performance metrics
- Anomaly detection visualization
- Feature importance analysis
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import numpy as np
import requests
import plotly.express as px
import plotly.graph_objects as go
from components.sidebar import render_sidebar
from components.topbar import render_topbar
from utils.data_loader import load_default_data

# --- Page Config ---
st.set_page_config(
    page_title="Lumen — ML Insights",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject custom CSS
try:
    with open("assets/styles.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
except:
    pass

# --- API Config ---
try:
    API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
except:
    API_BASE = "http://localhost:8000"

# --- Sidebar & Topbar ---
render_sidebar()
render_topbar("ML Insights", "Advanced AutoML Forecasting")

# --- Session State ---
if "training_results" not in st.session_state:
    st.session_state.training_results = None

# --- Data Loading ---
df = load_default_data()

# --- 1. AutoML Configuration ---
st.markdown("### 🛠 AutoML Configuration")
with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    with c1:
        model_type = st.selectbox("Select Model", 
                                  options=["random_forest", "xgboost", "linear"],
                                  format_func=lambda x: x.replace("_", " ").title())
    with c2:
        target_col = st.selectbox("Target Variable", 
                                  options=[c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])],
                                  index=0)
    with c3:
        train_btn = st.button("🚀 Train Model", type="primary", use_container_width=True)

if train_btn:
    with st.spinner(f"Training {model_type} on {target_col}..."):
        token = st.session_state.get("token")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            resp = requests.post(f"{API_BASE}/ml/train", 
                                 json={"model_type": model_type, "target_col": target_col},
                                 headers=headers, timeout=60)
            resp.raise_for_status()
            st.session_state.training_results = resp.json()
            st.success("Model trained and saved successfully!")
        except Exception as e:
            st.error(f"Training failed: {e}")

# --- 2. Training Results & Metrics ---
if st.session_state.training_results:
    res = st.session_state.training_results
    metrics = res["metrics"]
    feat_imp = res["feature_importance"]

    st.markdown("---")
    st.markdown(f"#### 📊 Results: {res['model_name']}")
    
    m1, m2, m3 = st.columns(3)
    m1.metric("R² Score", f"{metrics['r2']:.4f}", help="Coefficient of determination (higher is better)")
    m2.metric("Mean Absolute Error", f"{metrics['mae']:.2f}", help="Avg absolute difference between predicted and actual")
    m3.metric("Trained Rows", f"{metrics['trained_rows']:,}")

    # Feature Importance & Predictions Split
    left, right = st.columns([3, 2])
    with left:
        st.markdown("##### 🔑 Feature Importance")
        if "Note" in feat_imp:
            st.info(feat_imp["Note"])
        else:
            imp_df = pd.DataFrame(list(feat_imp.items()), columns=["Feature", "Importance"]).sort_values("Importance", ascending=True)
            fig = px.bar(imp_df, x="Importance", y="Feature", orientation="h",
                         title="Impact on Target Variable",
                         color_discrete_sequence=["#4F46E5"])
            fig.update_layout(height=400, margin=dict(l=0, r=0, t=30, b=0),
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)

# --- 3. Anomaly Detection ---
st.markdown("---")
st.markdown("### 🚨 Anomaly Detection")
col_to_detect = st.selectbox("Select column for anomaly detection", 
                             options=["revenue", "profit", "units", "cost"], 
                             index=0)

if st.button("🔍 Run Anomaly Detection"):
    with st.spinner("Analyzing outliers..."):
        token = st.session_state.get("token")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            resp = requests.get(f"{API_BASE}/ml/anomalies", params={"col": col_to_detect}, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            anomalies = pd.DataFrame(data["anomalies"])
            st.warning(f"Detected **{data['total_anomalies']}** potential anomalies in `{col_to_detect}`.")
            
            # Scatter Plot Visualization
            fig = px.scatter(df, x="date", y=col_to_detect, 
                             title=f"{col_to_detect.title()} Over Time with Anomalies",
                             color_discrete_sequence=["#94A3B8"])
            
            if not anomalies.empty:
                fig.add_trace(go.Scatter(x=anomalies["date"], y=anomalies[col_to_detect],
                                         mode='markers', name='Anomalies',
                                         marker=dict(color='#EF4444', size=10, symbol='x')))
            
            fig.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
            
            with st.expander("View Anomaly Data"):
                st.dataframe(anomalies, use_container_width=True, hide_index=True)
                
        except Exception as e:
            st.error(f"Anomaly detection failed: {e}")

# --- 4. Segment Economics (Legacy Upgrade) ---
st.markdown("---")
st.markdown("#### 🏢 Segment Analysis")
seg_df = df.groupby("customer_segment").agg({
    "revenue": "sum",
    "profit": "sum",
    "units": "mean"
}).reset_index()
seg_df["margin_pct"] = (seg_df["profit"] / seg_df["revenue"]) * 100

st.dataframe(seg_df.style.format({"revenue": "₹{:,.0f}", "profit": "₹{:,.0f}", "units": "{:.1f}", "margin_pct": "{:.1f}%"}),
             use_container_width=True, hide_index=True)
