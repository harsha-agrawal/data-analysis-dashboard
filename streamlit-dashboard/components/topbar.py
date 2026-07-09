"""Header bar with title, search, notifications and avatar."""
from __future__ import annotations
import streamlit as st


def render_topbar(title: str, subtitle: str = "") -> None:
    cols = st.columns([4, 3, 1])
    with cols[0]:
        st.markdown(
            f"<h2 style='margin:0;font-size:1.4rem;font-weight:700;'>{title}</h2>"
            f"<p style='margin:0;color:#64748B;font-size:0.85rem;'>{subtitle}</p>",
            unsafe_allow_html=True,
        )
    with cols[1]:
        # Provide a unique key so multiple pages/instances don't collide
        key = f"search-{title}"
        st.text_input("search", placeholder="🔍 Search metrics, products, regions…",
                       label_visibility="collapsed", key=key)
    with cols[2]:
        user = st.session_state.get("user", {})
        initials = "".join(p[0] for p in (user.get("email", "U U").split("@")[0]).split(".")[:2]).upper()
        st.markdown(
            f"<div style='display:flex;justify-content:flex-end;align-items:center;height:38px;'>"
            f"<div style='width:34px;height:34px;border-radius:999px;"
            f"background:linear-gradient(135deg,#4F46E5,#818CF8);color:white;"
            f"display:flex;align-items:center;justify-content:center;"
            f"font-weight:700;font-size:0.75rem;'>{initials}</div></div>",
            unsafe_allow_html=True,
        )
    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
