"""Sidebar branding + role chip. Streamlit renders page nav automatically."""
from __future__ import annotations
import streamlit as st


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            '<div class="lumen-logo">✦ Lumen</div>'
            '<div class="lumen-tagline">Analytics Cloud</div>',
            unsafe_allow_html=True,
        )

        user = st.session_state.get("user", {})
        perms = user.get("permissions", [])
        
        def has_p(p):
            return "*" in perms or p in perms
        if user:
            st.markdown(
                f"<div style='padding:12px;border:1px solid #E2E8F0;border-radius:12px;"
                f"background:#F8FAFC;margin-bottom:1rem;'>"
                f"<div style='font-size:0.75rem;color:#64748B;'>Signed in as</div>"
                f"<div style='font-weight:600;font-size:0.875rem;'>{user['email']}</div>"
                f"<span class='lumen-pill' style='margin-top:6px;display:inline-block;'>"
                f"{user['role']}</span>"
                f"{'<span class=lumen-pill style=margin-left:5px;background:#FEE2E2;color:#991B1B>Restricted</span>' if user.get('region_restriction') else ''}"
                f"</div>",
                unsafe_allow_html=True,
            )
            
            # --- Permission-based navigation overrides ---
            # Note: Streamlit pages in /pages are auto-discovered. 
            # To hide them, we would need to delete the files or use a custom router.
            # For this demo, we'll inject CSS to hide the links in the sidebar.
            hide_css = ""
            if not has_p("train_models"):
                hide_css += 'div[data-testid="stSidebarNav"] li:nth-child(4) { display: none; } '
            if not has_p("manage_scheduler"):
                hide_css += 'div[data-testid="stSidebarNav"] li:nth-child(8) { display: none; } '
            
            if hide_css:
                st.markdown(f"<style>{hide_css}</style>", unsafe_allow_html=True)

            if st.button("Sign out", use_container_width=True):
                st.session_state.pop("user", None)
                st.rerun()
