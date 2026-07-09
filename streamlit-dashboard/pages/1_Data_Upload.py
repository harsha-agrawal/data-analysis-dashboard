import streamlit as st
from components.sidebar import render_sidebar
from components.topbar import render_topbar
from utils.data_loader import load_uploaded, load_default_data
import requests
import pandas as pd
import io

render_sidebar()
render_topbar("Data Upload", "Bring in CSV or Excel files")

try:
    API_BASE = st.secrets.get("API_BASE", "http://localhost:8000")
except Exception:
    API_BASE = "http://localhost:8000"
token = st.session_state.get("token")
headers = {"Authorization": f"Bearer {token}"} if token else {}

# Optional: estimate revenue when dataset doesn't include it
try:
    default_price = st.secrets.get("DEFAULT_UNIT_PRICE", 1.0)
except Exception:
    default_price = 1.0
st.session_state.setdefault("revenue_unit_price", default_price)
price = st.number_input(
    "Estimate revenue per unit (used if dataset has no 'revenue')",
    value=float(st.session_state["revenue_unit_price"]),
    step=0.1,
    format="%.2f",
)
st.session_state["revenue_unit_price"] = price

uploaded = st.file_uploader("Drop a CSV or Excel file", type=["csv", "xlsx", "xls"])
if uploaded:
    # Send file to backend upload endpoint
    try:
        with st.spinner("Uploading to backend..."):
            files = {"file": (uploaded.name, uploaded.getvalue())}
            resp = requests.post(f"{API_BASE}/upload/", files=files, timeout=30, headers=headers)
        resp.raise_for_status()
        result = resp.json()
        st.success(f"Backend inserted {result.get('inserted_rows', 0):,} rows from {result.get('file')}")
        st.session_state["file_name"] = result.get("file")

        # Also load the uploaded file locally into session state so other pages update immediately
        try:
            df_local = load_uploaded(uploaded)
            st.session_state["uploaded_df"] = df_local
            st.dataframe(df_local.head(50), use_container_width=True)
        except Exception:
            # Fallback to a small preview from backend if local parsing fails
            with st.spinner("Fetching preview..."):
                r2 = requests.get(f"{API_BASE}/transactions/?limit=50", timeout=15, headers=headers)
            r2.raise_for_status()
            preview = pd.DataFrame(r2.json())
            st.session_state["uploaded_df"] = preview
            st.dataframe(preview.head(50), use_container_width=True)
    except Exception as e:
        st.error(f"Upload failed: {e}")

if st.button("Use sample dataset", type="primary"):
    st.session_state.pop("uploaded_df", None)
    st.session_state["file_name"] = "sample_sales.csv"
    st.toast("Sample data restored", icon="✅")

st.caption(f"Currently loaded: **{st.session_state.get('file_name', 'sample_sales.csv')}**")
