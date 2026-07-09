"""Multiselect filters + slider; returns dict consumable by apply_filters."""
from __future__ import annotations
import streamlit as st
import pandas as pd


def render_filters(df: pd.DataFrame) -> dict:
    def _safe_unique(col):
        if col not in df.columns: return []
        # Filter out None/NaN and ensure strings
        return sorted([str(x) for x in df[col].unique() if pd.notna(x)])

    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            regions_list = _safe_unique("region")
            regions = st.multiselect("Region", regions_list)
        with c2:
            products_list = _safe_unique("product")
            products = st.multiselect("Product", products_list)
        with c3:
            segments_list = _safe_unique("customer_segment")
            segments = st.multiselect("Customer segment", segments_list)
    return {"regions": regions, "products": products, "segments": segments}


def apply_filters(df: pd.DataFrame, f: dict) -> pd.DataFrame:
    out = df
    if f.get("regions") and "region" in out.columns:
        out = out[out["region"].isin(f["regions"])]
    if f.get("products") and "product" in out.columns:
        out = out[out["product"].isin(f["products"])]
    if f.get("segments") and "customer_segment" in out.columns:
        out = out[out["customer_segment"].isin(f["segments"])]
    return out

