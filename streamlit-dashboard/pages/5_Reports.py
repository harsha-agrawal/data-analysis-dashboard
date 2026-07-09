import streamlit as st
from components.sidebar import render_sidebar
from components.topbar import render_topbar
import requests
import pandas as pd
from datetime import datetime
from utils.data_loader import load_default_data
from utils.exports import build_pdf_report

render_sidebar()
render_topbar("Reports", "Generated reports and downloads")

try:
    API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
except Exception:
    API_BASE = "http://localhost:8000"
token = st.session_state.get("token")
headers = {"Authorization": f"Bearer {token}"} if token else {}

st.markdown("Click Refresh to list generated reports stored on the backend.")
if st.button("Refresh"):
    try:
        with st.spinner("Fetching reports..."):
            resp = requests.get(f"{API_BASE}/reports/list", timeout=10, headers=headers)
        resp.raise_for_status()
        reports = resp.json()
        if not reports:
            st.info("No reports found.")
        else:
            df = pd.DataFrame(reports)
            df["size_kb"] = (df["size"] / 1024).round(1)
            df["created_at"] = pd.to_datetime(df["created_at"]).dt.tz_localize(None)
            st.dataframe(df[["file_name", "size_kb", "created_at"]].rename(columns={"file_name":"File","size_kb":"Size (KB)","created_at":"Created"}), use_container_width=True)
            for r in reports:
                col1, col2 = st.columns([4,1])
                with col1:
                    st.markdown(f"**{r['file_name']}** — {r['created_at']} — {round(r['size']/1024,1)} KB")
                with col2:
                    if st.button(f"Download {r['report_id']}"):
                        try:
                            with st.spinner("Downloading report..."):
                                resp = requests.get(f"{API_BASE}{r['download_url']}", headers=headers, timeout=20)
                            resp.raise_for_status()
                            data = resp.content
                            st.download_button("Save report", data, file_name=r['file_name'], mime='application/pdf')
                        except Exception as e:
                            st.error(f"Download failed: {e}")
    except Exception as e:
        st.error(f"Failed to fetch reports: {e}")


# Local export controls (same as before)
st.markdown("---")
# Export & share section (do not re-render topbar/sidebar)
df = st.session_state.get("uploaded_df", load_default_data())

c1, c2 = st.columns(2)
with c1:
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇ Export CSV", csv, file_name="export.csv", mime="text/csv",
                        type="primary", use_container_width=True)
with c2:
    try:
        pdf = build_pdf_report(df)
        st.download_button("📄 Download PDF report", pdf, file_name="lumen_report.pdf",
                            mime="application/pdf", use_container_width=True)
    except Exception as e:
        st.error(f"Cannot build PDF report for this dataset: {e}")
