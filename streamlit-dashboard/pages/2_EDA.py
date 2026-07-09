import streamlit as st
import plotly.express as px
from components.sidebar import render_sidebar
from components.topbar import render_topbar
from utils.data_loader import load_default_data

render_sidebar()
render_topbar("EDA", "Statistics & distributions")

df = st.session_state.get("uploaded_df", load_default_data())
st.markdown("#### Numeric summary")
st.dataframe(df.describe().T, use_container_width=True)

st.markdown("#### Correlation matrix")
num = df.select_dtypes("number")
if num.shape[1] >= 2:
    fig = px.imshow(num.corr(), color_continuous_scale=[[0, "#EF4444"], [0.5, "#FFFFFF"], [1, "#4F46E5"]],
                     zmin=-1, zmax=1, text_auto=".2f", aspect="auto")
    fig.update_layout(height=420, paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Not enough numeric columns to display a correlation matrix. Numeric columns found: " + ", ".join(num.columns.astype(str)))

st.markdown("#### Numeric distribution")
numeric_cols = num.columns.tolist()
if "revenue" in numeric_cols:
    measure = "revenue"
elif numeric_cols:
    measure = numeric_cols[0]
    st.info(f"Using available numeric column '{measure}' for distribution plot.")
else:
    st.warning("No numeric columns available to plot distributions.")
    measure = None

if measure:
    fig = px.histogram(df, x=measure, nbins=30, color_discrete_sequence=["#4F46E5"])
    fig.update_layout(height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)
