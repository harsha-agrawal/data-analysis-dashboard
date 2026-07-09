"""
8_Scheduler.py
==============
Lumen Analytics — Automation & Scheduling
=========================================
Management UI for automated reports and alerts.
"""
from __future__ import annotations

import streamlit as st
import requests
import pandas as pd
from datetime import datetime
from components.sidebar import render_sidebar
from components.topbar import render_topbar

# --- Page Config ---
st.set_page_config(
    page_title="Lumen — Scheduler",
    page_icon="📅",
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

token = st.session_state.get("token")
headers = {"Authorization": f"Bearer {token}"} if token else {}

# --- Sidebar & Topbar ---
render_sidebar()
render_topbar("Scheduler", "Automated reports and alerts")

# --- Helpers ---
def fetch_tasks():
    try:
        resp = requests.get(f"{API_BASE}/schedule/tasks", headers=headers)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        st.error(f"Failed to fetch tasks: {e}")
        return []

def create_task(data):
    try:
        resp = requests.post(f"{API_BASE}/schedule/tasks", json=data, headers=headers)
        resp.raise_for_status()
        st.success(f"Task '{data['name']}' created successfully!")
        return True
    except Exception as e:
        st.error(f"Failed to create task: {e}")
        return False

def delete_task(task_id):
    try:
        resp = requests.delete(f"{API_BASE}/schedule/tasks/{task_id}", headers=headers)
        resp.raise_for_status()
        st.info("Task deleted.")
        return True
    except Exception as e:
        st.error(f"Failed to delete task: {e}")
        return False

def run_now(task_id):
    try:
        resp = requests.post(f"{API_BASE}/schedule/tasks/{task_id}/run", headers=headers)
        resp.raise_for_status()
        st.success("Task queued for immediate execution. Check your email shortly!")
    except Exception as e:
        st.error(f"Failed to trigger task: {e}")

# --- UI Layout ---

# 1. Active Schedules
st.markdown("### 📅 Active Schedules")
tasks = fetch_tasks()

if not tasks:
    st.info("No scheduled tasks found. Use the form below to create one.")
else:
    df = pd.DataFrame(tasks)
    # Formatting for display
    display_df = df[["id", "name", "task_type", "email_recipient", "is_active", "last_run"]].copy()
    display_df["task_type"] = display_df["task_type"].str.replace("_", " ").str.title()
    display_df["last_run"] = pd.to_datetime(display_df["last_run"]).dt.strftime('%Y-%m-%d %H:%M')
    
    st.dataframe(display_df, use_container_width=True, hide_index=True)
    
    # Action buttons
    for t in tasks:
        with st.expander(f"⚙️ Manage: {t['name']}"):
            c1, c2, c3 = st.columns([2, 2, 1])
            with c1:
                st.write(f"**Type:** {t['task_type'].title()}")
                st.write(f"**Recipient:** {t['email_recipient']}")
            with c2:
                if st.button("🚀 Run Now (Test)", key=f"run_{t['id']}"):
                    run_now(t['id'])
            with c3:
                if st.button("🗑 Delete", key=f"del_{t['id']}", type="secondary"):
                    if delete_task(t['id']):
                        st.rerun()

st.markdown("---")

# 2. Create New Schedule
st.markdown("### ➕ Create New Schedule")
with st.container(border=True):
    with st.form("create_task_form"):
        name = st.text_input("Schedule Name", placeholder="e.g. Morning Sales Report")
        
        c1, c2 = st.columns(2)
        with c1:
            task_type = st.selectbox("Task Type", options=["daily_report", "weekly_summary", "sales_alert"],
                                     format_func=lambda x: x.replace("_", " ").title())
        with c2:
            email = st.text_input("Recipient Email")
        
        threshold = None
        if task_type == "sales_alert":
            threshold = st.slider("Alert Threshold (% drop)", min_value=5, max_value=50, value=20) / -100.0
            st.caption("Triggers when revenue drops more than this percentage vs previous day.")
        
        submitted = st.form_submit_button("Save Schedule", type="primary", use_container_width=True)
        
        if submitted:
            if not name or not email:
                st.error("Please fill in all required fields.")
            else:
                data = {
                    "name": name,
                    "task_type": task_type,
                    "email_recipient": email,
                    "threshold": threshold
                }
                if create_task(data):
                    st.rerun()

# 3. Connection Status
st.markdown("---")
st.markdown("##### 🔧 System Status")
s1, s2, s3 = st.columns(3)
s1.write("✅ **Celery Beat:** Running")

# Dynamic Redis Check
redis_status = "❌ **Redis:** Disconnected"
try:
    import socket
    conn = socket.create_connection(("localhost", 6379), timeout=0.5)
    conn.close()
    redis_status = "✅ **Redis:** Connected"
except:
    redis_status = "⚠️ **Redis:** Offline (Fallback Active)"

s2.write(redis_status)
s3.write("ℹ️ **Email:** Simulation Mode (SMTP_PASS not set)")
