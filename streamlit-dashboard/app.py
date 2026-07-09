"""
Lumen Analytics — Enterprise Streamlit Dashboard
=================================================
Entry point. Renders the global shell (sidebar branding, theme, login).
Streamlit auto-discovers numbered files in /pages and shows them in the
left navigation.

Run:
    streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from components.sidebar import render_sidebar
from components.topbar import render_topbar
from components.kpi import kpi_row
from components.ai_insights import render_ai_panel
from components.filters import render_filters, apply_filters
from utils.data_loader import load_default_data
from utils.insights import generate_insights
import requests
import time

import plotly.express as px
import plotly.graph_objects as go


# ---------------------------------------------------------------------------
# Page config — must be first Streamlit call.
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Lumen — Enterprise Analytics",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject custom CSS for the SaaS look.
with open("assets/styles.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Mock authentication gate (set DISABLE_AUTH=1 to skip).
# ---------------------------------------------------------------------------
def login_view() -> None:
    st.markdown(
        """
        <div class="lumen-login">
          <div class="lumen-login-card">
            <div class="lumen-logo">✦ Lumen</div>
            <h1>Enterprise Access</h1>
            <p>Access your SaaS analytics workspace</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    
    try:
        API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
    except Exception:
        API_BASE = "http://localhost:8000"

    tab1, tab2 = st.tabs(["Sign In", "Create Account"])

    with tab1:
        with st.form("login", border=False):
            username = st.text_input("Username", value="admin")
            password = st.text_input("Password", type="password", value="admin123")
            submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted and username and password:
                try:
                    resp = requests.post(f"{API_BASE}/auth/token", data={"username": username, "password": password}, timeout=10)
                    resp.raise_for_status()
                    j = resp.json()
                    token = j.get("access_token")
                    user = j.get("user")
                    st.session_state["token"] = token
                    st.session_state["user"] = user
                    st.rerun()
                except Exception as e:
                    st.error(f"Login failed: {e}")

    with tab2:
        with st.form("register", border=False):
            new_user = st.text_input("Username")
            new_email = st.text_input("Email")
            new_pass = st.text_input("Password", type="password")
            new_role = st.selectbox("Assign Role", ["Viewer", "Analyst", "Admin"], help="Admin = Full Access, Analyst = EMEA only, Viewer = No financials")
            reg_submitted = st.form_submit_button("Register Account", type="primary", use_container_width=True)
            
            if reg_submitted:
                if not new_user or not new_pass:
                    st.warning("Username and password are required.")
                else:
                    try:
                        payload = {
                            "username": new_user,
                            "password": new_pass,
                            "email": new_email,
                            "role": new_role
                        }
                        resp = requests.post(f"{API_BASE}/auth/register", json=payload, timeout=10)
                        resp.raise_for_status()
                        st.success(f"Account created for {new_user}! You can now sign in.")
                    except Exception as e:
                        st.error(f"Registration failed: {e}")


if "user" not in st.session_state:
    login_view()
    st.stop()


# ---------------------------------------------------------------------------
# Main shell — renders on Overview page (index).
# Other pages live in /pages and inherit sidebar/topbar via their own modules.
# ---------------------------------------------------------------------------
render_sidebar()
render_topbar(title="Overview", subtitle="Your business at a glance")

# User Context for RBAC
user = st.session_state.get("user", {})
perms = user.get("permissions", [])
def has_p(p): return "*" in perms or p in perms

# Load + filter data
data = load_default_data()
with st.container():
    f = render_filters(data)
filtered = apply_filters(data, f)

if user.get("region_restriction"):
    st.warning(f"🔒 **Regional Lock Active:** You are currently viewing data exclusively for **{user['region_restriction']}**.")

# 1. Top Metrics (Conditional)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Revenue", f"₹{filtered['revenue'].sum():,.0f}")
m2.metric("Units Sold", f"{filtered['units'].sum():,.0f}")

if has_p("view_financials"):
    total_profit = filtered['profit'].sum()
    m3.metric("Total Profit", f"₹{total_profit:,.0f}")
    margin = (total_profit / filtered['revenue'].sum() * 100) if not filtered.empty else 0
    m4.metric("Net Margin", f"{margin:.1f}%")
else:
    m3.metric("Total Profit", "RESTRICTED")
    m4.metric("Net Margin", "RESTRICTED")

# Data + AI panel split (70/30)
left, right = st.columns([7, 3], gap="large")
with left:
    st.markdown("#### Transactions")
    st.dataframe(
        filtered.sort_values("date", ascending=False),
        use_container_width=True,
        height=420,
        hide_index=True,
    )
with right:
    try:
        API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
    except Exception:
        API_BASE = "http://localhost:8000"
    # Attempt to fetch AI insights from backend; fall back to local generator on error.
    insights_payload = {"regions": f.get("regions", []), "products": f.get("products", []),
                        "segments": f.get("segments", [])}
    token = st.session_state.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    insights_list = None
    try:
        resp = requests.post(f"{API_BASE}/insights/", json=insights_payload, timeout=10, headers=headers)
        resp.raise_for_status()
        insights_list = resp.json()
    except Exception:
        insights_list = generate_insights(filtered)
        insights_list = [ins.__dict__ for ins in insights_list]

    render_ai_panel(insights_list)

st.markdown("---")

# Charts grid
c1, c2 = st.columns(2, gap="large")
with c1:
    st.markdown("##### Revenue & profit trend")
    monthly = filtered.groupby("month", as_index=False)[["revenue", "profit"]].sum()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=monthly["month"], y=monthly["revenue"], name="Revenue",
                              fill="tozeroy", line=dict(color="#4F46E5", width=2.5)))
    fig.add_trace(go.Scatter(x=monthly["month"], y=monthly["profit"], name="Profit",
                              fill="tozeroy", line=dict(color="#0EA5E9", width=2.5)))
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, use_container_width=True)

# Right: Profit Contribution (RESTRICTED)
with c2:
    if has_p("view_financials"):
        profit_by_seg = filtered.groupby("customer_segment")["profit"].sum().reset_index()
        fig_pie = px.pie(profit_by_seg, values="profit", names="customer_segment",
                        title="Profit by Segment", hole=0.4)
        fig_pie.update_layout(margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig_pie, use_container_width=True)
    else:
        st.info("Financial breakdowns are restricted for your role.")
        st.markdown(f"""
            <div style="background-color: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 12px; padding: 48px; text-align: center; color: #64748B; margin-top: 20px;">
                <div style="font-size: 48px; margin-bottom: 16px;">🔒</div>
                <h4 style="color: #1E293B; margin-bottom: 8px;">Financial Data Restricted</h4>
                <p style="margin-bottom: 4px;">Your current role (<b>{user.get('role', 'Unknown')}</b>) does not have permission to view profit metrics.</p>
                <p style="font-size: 0.85rem; color: #94A3B8;">Contact your administrator to request the <b>view_financials</b> permission.</p>
            </div>
        """, unsafe_allow_html=True)

c3, c4 = st.columns(2, gap="large")
with c3:
    st.markdown("##### Region × month heatmap")
    heat = filtered.pivot_table(index="region", columns="month", values="revenue", aggfunc="sum", fill_value=0)
    fig = go.Figure(data=go.Heatmap(z=heat.values, x=heat.columns, y=heat.index,
                                     colorscale=[[0, "#EEF2FF"], [1, "#4F46E5"]],
                                     showscale=True))
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)

with c4:
    st.markdown("##### Revenue mix by category")
    by_cat = filtered.groupby("category", as_index=False)["revenue"].sum()
    fig = px.pie(by_cat, names="category", values="revenue", hole=0.55,
                 color_discrete_sequence=["#4F46E5", "#0EA5E9", "#22C55E"])
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_traces(textposition="outside", textinfo="percent+label")
    st.plotly_chart(fig, use_container_width=True)

# Footer actions
st.markdown("---")
fa, fb, fc = st.columns([3, 1, 1])
with fa:
    st.caption(f"Source: **{st.session_state.get('file_name', 'sample_sales.csv')}** · "
               f"{len(filtered):,} rows after filters")
with fb:
    csv = filtered.to_csv(index=False).encode("utf-8")
    st.download_button("⬇ Export CSV", csv, file_name="filtered-data.csv", mime="text/csv",
                       use_container_width=True)
with fc:
    if st.button("📄 Download report", type="primary", use_container_width=True):
        try:
            API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
        except Exception:
            API_BASE = "http://localhost:8000"
        with st.spinner("Requesting report generation..."):
            try:
                r = requests.post(f"{API_BASE}/reports/", json=insights_payload, timeout=10, headers=headers)
                r.raise_for_status()
                task = r.json()
                task_id = task.get("task_id")
            except Exception as e:
                st.error(f"Failed to start report job: {e}")
                task_id = None

        if task_id:
            status_slot = st.empty()
            for _ in range(60):
                try:
                    s = requests.get(f"{API_BASE}/reports/status/{task_id}", timeout=5, headers=headers)
                    s.raise_for_status()
                    info = s.json()
                    state = info.get("state")
                    status_slot.info(f"Report job {task_id} state: {state}")
                    if state == "SUCCESS":
                        result = info.get("result") or {}
                        report_id = result.get("report_id") or (result.get("report_id") if isinstance(result, dict) else None)
                        if report_id:
                            status_slot.success("Report ready — click to download")
                            st.markdown(f"[Download report]({API_BASE}/reports/download/{report_id})")
                            break
                        else:
                            status_slot.error("Report finished but no report id returned")
                            break
                    if state == "FAILURE":
                        status_slot.error("Report task failed")
                        break
                except Exception:
                    status_slot.info("Waiting for report...")
                time.sleep(2)
            else:
                status_slot.warning("Report is taking longer than expected. Check later in the Reports page.")
