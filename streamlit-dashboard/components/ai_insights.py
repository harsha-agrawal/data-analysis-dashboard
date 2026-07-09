"""AI insights panel with rule-based / statistical insights."""
from __future__ import annotations
import streamlit as st
from utils.insights import Insight


def render_ai_panel(insights: list[Insight]) -> None:
    st.markdown(
        "<div style='display:flex;align-items:center;gap:8px;margin-bottom:12px;'>"
        "<h4 style='margin:0;'>✦ AI Insights</h4>"
        "<span class='lumen-pill'>Live</span></div>",
        unsafe_allow_html=True,
    )
    if not insights:
        st.info("No data to analyze.")
        return
    for ins in insights:
        kind = ins.get("kind") if isinstance(ins, dict) else ins.kind
        title = ins.get("title") if isinstance(ins, dict) else ins.title
        detail = ins.get("detail") if isinstance(ins, dict) else ins.detail
        st.markdown(
            f"<div class='lumen-ai-card {kind}'>"
            f"<div class='lumen-ai-title'>{title}</div>"
            f"<div class='lumen-ai-detail'>{detail}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    if st.button("📄 Generate report", type="primary", use_container_width=True,
                  key="ai_panel_report"):
        st.toast("Report generated — see Reports page", icon="✅")
