import streamlit as st

from database.db import create_user, login_user


def register(username, password):
    return create_user(username, password)


def login(username, password):
    user = login_user(username, password)
    if user:
        st.session_state.logged_in = True
        st.session_state.user_id = user[0]
        st.session_state.username = user[1]
        return True
    return False


def logout():
    st.session_state.logged_in = False
    st.session_state.user_id = None
    st.session_state.username = ""
    st.session_state.result = ""
    st.session_state.score_result = ""
    st.session_state.selected_history = None
    st.session_state.optimized_result = ""
    st.session_state.operation_result = ""
    st.session_state.has_generated = False
    st.session_state.has_analyzed = False
    st.session_state.has_operation = False
    st.session_state.current_content_id = None
    st.session_state.selected_content_detail = None
    st.session_state.dash_keyword = ""
    st.session_state.dash_platform = "全部"
