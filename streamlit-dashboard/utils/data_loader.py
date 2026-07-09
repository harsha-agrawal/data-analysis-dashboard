"""Data loader with caching + sample dataset generator."""
from __future__ import annotations
import os
import numpy as np
import pandas as pd
import streamlit as st


REGIONS = [
    "Mumbai, Maharashtra", "Bengaluru, Karnataka", "Chennai, Tamil Nadu", "Ahmedabad, Gujarat", "New Delhi, Delhi", 
    "Kolkata, West Bengal", "Lucknow, Uttar Pradesh", "Hyderabad, Telangana", "Jaipur, Rajasthan", "Amritsar, Punjab", 
    "Kochi, Kerala", "Bhopal, Madhya Pradesh"
]
PRODUCTS = [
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
SEGMENTS = ["Enterprise", "Mid-Market", "SMB"]


def _generate(rows: int = 720, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    today = pd.Timestamp.today().normalize()
    start = today - pd.DateOffset(months=11)

    months = pd.date_range(start, periods=12, freq="MS")
    out = []
    for i in range(rows):
        m = months[rng.integers(0, 12)]
        d = m + pd.Timedelta(days=int(rng.integers(0, 28)))
        region = REGIONS[rng.integers(0, len(REGIONS))]
        product, category, price = PRODUCTS[rng.integers(0, len(PRODUCTS))]
        segment = SEGMENTS[rng.integers(0, len(SEGMENTS))]

        region_mult = {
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
        }[region]
        season = 1.25 if d.month >= 10 else 0.9 if d.month <= 2 else 1.0
        seg_mult = {"Enterprise": 1.6, "Mid-Market": 1.0, "SMB": 0.55}[segment]

        units = max(1, int((1 + rng.random() * 12) * region_mult * season))
        noise = 0.85 + rng.random() * 0.4
        revenue = int(units * price * noise * seg_mult)
        cost = int(revenue * (0.45 + rng.random() * 0.15))
        out.append({
            "id": i + 1,
            "date": d.strftime("%Y-%m-%d"),
            "month": d.strftime("%Y-%m"),
            "region": region,
            "product": product,
            "category": category,
            "units": units,
            "revenue": revenue,
            "cost": cost,
            "profit": revenue - cost,
            "customer_segment": segment,
        })
    df = pd.DataFrame(out).sort_values("date").reset_index(drop=True)
    # Inject anomalies
    df.loc[10, "revenue"] = df.loc[10, "revenue"] * 4
    df.loc[10, "profit"] = df.loc[10, "revenue"] - df.loc[10, "cost"]
    df.loc[200, "revenue"] = int(df.loc[200, "revenue"] * 0.1)
    df.loc[200, "profit"] = df.loc[200, "revenue"] - df.loc[200, "cost"]
    return df


# Helper to check if we are in a Streamlit context
def _is_st():
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except ImportError:
        return False

# Conditional cache decorator
def _cache_data(**kwargs):
    if _is_st():
        return st.cache_data(**kwargs)
    return lambda x: x  # No-op decorator if not in Streamlit

@_cache_data(show_spinner=False)
def _load_sample_file(path: str) -> pd.DataFrame:
    if os.path.exists(path):
        return pd.read_csv(path)
    return _generate()

def load_default_data() -> pd.DataFrame:
    """Load bundled sample CSV if present, else generate on the fly.
    Prioritizes st.session_state['uploaded_df'] if available (Streamlit only).
    """
    if _is_st():
        if "uploaded_df" in st.session_state:
            return normalize_columns(st.session_state["uploaded_df"])

    sample_path = "data/sample_sales.csv"
    df = _load_sample_file(sample_path)
    
    # ensure dummy file exists for next load if it was just generated
    if not os.path.exists(sample_path):
        os.makedirs("data", exist_ok=True)
        df.to_csv(sample_path, index=False)
    
    if _is_st():
        st.session_state.setdefault("file_name", "sample_sales.csv")

    return normalize_columns(df)




@_cache_data(show_spinner="Parsing file…")
def load_uploaded(file) -> pd.DataFrame:
    if file.name.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file)
    else:
        df = pd.read_csv(file)
    return normalize_columns(df)


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names and map common synonyms to canonical names used across the app.
    Ensures that critical columns (region, revenue, etc.) always exist in the output dataframe.
    """
    df = df.copy()
    # canonical name -> possible variants
    mapping = {
        "revenue": {"revenue", "amount", "sale_amount", "total", "price", "sales", "sales_amount", "production_val", "value"},
        "date": {"date", "order_date", "sold_date", "transaction_date", "timestamp", "year", "harvest_date"},
        "month": {"month", "period", "season"},
        "product": {"product", "prod", "product_name", "item", "crop", "crop_type", "variety"},
        "category": {"category", "cat", "product_category", "crop_class"},
        "customer_segment": {"customer_segment", "segment", "cust_seg", "customer_type", "farmer_category", "farmer_type"},
        "units": {"units", "quantity", "qty", "land_area_acres", "area_acres", "hectares", "acreage"},
        "cost": {"cost", "cogs", "expense", "production_cost"},
        "profit": {"profit", "margin", "gross_profit", "net_income"},
        "region": {"region", "district", "location", "state", "province", "village", "taluka", "mandal"},
    }

    # build reverse lookup for variants
    rev = {}
    for canon, variants in mapping.items():
        for v in variants:
            rev[v] = canon

    # map existing columns
    col_map = {}
    for col in df.columns:
        key = str(col).strip().lower()
        if key in rev:
            col_map[col] = rev[key]
        else:
            col_map[col] = col

    df = df.rename(columns=col_map)

    # Ensure critical columns exist even as empty/null if missing
    critical_cols = {
        "region": "Unknown",
        "product": "Other",
        "customer_segment": "Standard",
        "category": "Uncategorized",
        "revenue": 0.0,
        "profit": 0.0,
        "units": 0.0,
        "cost": 0.0,
        "date": pd.Timestamp.now().strftime("%Y-%m-%d"),
    }
    for col, default in critical_cols.items():
        if col not in df.columns:
            df[col] = default

    # Coerce numeric columns
    for num_col in ["revenue", "units", "cost", "profit"]:
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0.0)

    # Derive month from date if missing
    if "month" not in df.columns and "date" in df.columns:
        try:
            parsed = pd.to_datetime(df["date"], errors="coerce")
            if parsed.notna().any():
                df["month"] = parsed.dt.strftime("%Y-%m")
            else:
                df["month"] = "Unknown"
        except Exception:
            df["month"] = "Unknown"
    
    if "month" not in df.columns:
        df["month"] = "Unknown"

    # If revenue is missing but units exist, estimate revenue using a unit price from session or secrets
    if "revenue" not in df.columns and "units" in df.columns:
        try:
            unit_price = None
            if _is_st():
                try:
                    unit_price = float(st.session_state.get("revenue_unit_price", None))
                except Exception:
                    pass
            
            if unit_price is None:
                try:
                    # In backend, st.secrets might not be available
                    if _is_st():
                        unit_price = float(st.secrets.get("DEFAULT_UNIT_PRICE", 1.0))
                    else:
                        unit_price = 1.0
                except Exception:
                    unit_price = 1.0
            df["revenue"] = pd.to_numeric(df["units"], errors="coerce") * unit_price
        except Exception:
            pass

    return df
