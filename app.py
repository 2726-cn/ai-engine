import streamlit as st

from database.db import init_db
from utils.helpers import (
    init_session_state,
    load_global_css,
    render_login_page,
    render_sidebar_user,
    render_sidebar_history,
)
from views import render_generate_page, render_dashboard_page

init_db()

st.set_page_config(page_title="AI Content OS — 新媒体内容运营", layout="wide")

load_global_css()

init_session_state()

if not st.session_state.logged_in:
    render_login_page()
    st.stop()

# ---------- Hero ----------

st.markdown(
    """
    <div class="page-hero-title gradient-text">AI Content Operating System</div>
    <div class="page-hero-sub">AI驱动的新媒体内容运营工作流平台</div>
    """,
    unsafe_allow_html=True,
)

# ---------- Top navigation (replaces sidebar.radio) ----------

st.markdown('<div class="top-nav-row">', unsafe_allow_html=True)
nav_c1, nav_c2 = st.columns(2)
with nav_c1:
    if st.button(
        "内容生成",
        use_container_width=True,
        key="nav_generate",
        type="primary" if st.session_state.get("current_page", "内容生成") == "内容生成" else "secondary",
    ):
        st.session_state.current_page = "内容生成"
        st.rerun()
with nav_c2:
    if st.button(
        "内容管理",
        use_container_width=True,
        key="nav_dashboard",
        type="primary" if st.session_state.get("current_page") == "内容管理" else "secondary",
    ):
        st.session_state.current_page = "内容管理"
        st.rerun()
st.markdown("</div>", unsafe_allow_html=True)

# ---------- Sidebar ----------

render_sidebar_user()
render_sidebar_history()

# ---------- Page dispatch ----------

if st.session_state.get("current_page", "内容生成") == "内容生成":
    render_generate_page()
elif st.session_state.get("current_page") == "内容管理":
    render_dashboard_page()
