import streamlit as st
import plotly.express as px
from components.sidebar import render_sidebar
from components.topbar import render_topbar
from utils.data_loader import load_default_data
import pandas as pd

render_sidebar()
render_topbar("Visualization Studio", "Build custom charts")

df = st.session_state.get("uploaded_df", load_default_data())


expected_measures = ["revenue", "profit", "units", "cost"]

# Determine which dims (categorical) and measures (numeric) are available in the dataframe.
# For dimensions, prefer canonical names but also include any non-numeric columns (excluding obvious ids).
exclude_dim_cols = {"id", "index", "date", "date_parsed", "_month_dt"}
available_dims = [c for c in df.columns if c not in exclude_dim_cols and not pd.api.types.is_numeric_dtype(df[c])]
# Ensure canonical favorites are first if present
fav_dims = [d for d in ["region", "product", "category", "customer_segment", "month"] if d in available_dims]
other_dims = [d for d in available_dims if d not in fav_dims]
available_dims = fav_dims + other_dims

available_measures = [m for m in expected_measures if m in df.columns]
# also accept any numeric column as measure
numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
for c in numeric_cols:
    if c not in available_measures:
        available_measures.append(c)

if not available_dims:
    st.error("No categorical dimensions available in the loaded dataset (expected one of: region, product, category, customer_segment, month). Please upload a dataset with those columns or use the sample dataset.")
    st.stop()

if not available_measures:
    st.error("No numeric measures available in the loaded dataset (expected one of: revenue, profit, units, cost). Please upload a dataset with those columns or use the sample dataset.")
    st.stop()

c1, c2, c3 = st.columns(3)
with c1:
    dim = st.selectbox("Dimension", available_dims, index=0)
with c2:
    measure = st.selectbox("Measure", available_measures, index=0)
with c3:
    chart_type = st.radio("Type", ["Bar", "Line", "Pie"], horizontal=True)

try:
    agg = df.groupby(dim, as_index=False)[measure].sum()
except KeyError as e:
    st.error(f"Selected column missing from data: {e}")
    st.stop()
if dim != "month":
    agg = agg.sort_values(measure, ascending=False)

palette = ["#4F46E5", "#0EA5E9", "#22C55E", "#F59E0B", "#EF4444", "#A855F7"]
if chart_type == "Bar":
    fig = px.bar(agg, x=dim, y=measure, color=dim, color_discrete_sequence=palette)
elif chart_type == "Line":
    fig = px.line(agg, x=dim, y=measure, markers=True, color_discrete_sequence=["#4F46E5"])
else:
    fig = px.pie(agg, names=dim, values=measure, hole=0.5, color_discrete_sequence=palette)
fig.update_layout(height=480, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                   showlegend=False)
st.plotly_chart(fig, use_container_width=True)
