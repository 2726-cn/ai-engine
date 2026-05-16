import streamlit as st

from database.db import delete_content, get_content_by_id, search_contents
from utils.helpers import render_section_cards


# ---------- callbacks ----------

def _on_view_detail(content_id):
    st.session_state.selected_content_detail = int(content_id)


def _on_back_to_list():
    st.session_state.selected_content_detail = None


def _on_reset_filters():
    st.session_state.dash_keyword = ""
    st.session_state.dash_platform = "全部"


def _on_delete(content_id):
    cid = int(content_id)
    delete_content(cid)
    if st.session_state.get("selected_content_detail") == cid:
        st.session_state.selected_content_detail = None
    if (
        st.session_state.get("selected_history")
        and st.session_state.selected_history.get("id") == cid
    ):
        st.session_state.selected_history = None
    if st.session_state.get("current_content_id") == cid:
        st.session_state.current_content_id = None
    st.session_state["__deleted_flash__"] = True


# ---------- views ----------

def _render_full_record_detail():
    cid = int(st.session_state.selected_content_detail)
    row = get_content_by_id(st.session_state.user_id, cid)

    if not row:
        st.error("内容不存在或无权访问")
        st.session_state.selected_content_detail = None
        return

    st.markdown("## 完整内容记录")
    st.caption(
        f"{row['topic']} · {row['platform']} · {row['created_at']}"
    )

    def _area_block(title, field_key, body):
        with st.container(border=True):
            st.markdown(f"### {title}")
            if (body or "").strip():
                render_section_cards(body, key_prefix=f"detail_{cid}_{field_key}")
            else:
                st.markdown(
                    f'<div class="empty-block">（暂无{title}）</div>',
                    unsafe_allow_html=True,
                )

    _area_block("原始生成内容", "raw", row["result"] or "")
    _area_block("标题分析", "ta", row.get("title_analysis") or "")
    _area_block("AI 运营建议", "oa", row.get("operation_advice") or "")
    _area_block("一键爆款优化", "oc", row.get("optimized_content") or "")

    st.divider()
    st.button(
        "返回内容列表",
        use_container_width=True,
        key=f"btn_back_{cid}",
        on_click=_on_back_to_list,
    )


def _build_preview(result, length=140):
    text = (result or "").strip().replace("\n", " ")
    if len(text) > length:
        return text[:length] + "…"
    return text


def _render_empty_state():
    with st.container(border=True):
        st.markdown(
            """
            <div style="text-align:center;padding:3rem 1rem;">
              <div style="font-size:2.5rem;margin-bottom:0.5rem;opacity:0.4;">📝</div>
              <div style="font-size:1.1rem;font-weight:600;color:#e2e8f0;">还没有内容记录</div>
              <div style="color:#94a3b8;margin-top:0.3rem;">开始创建第一篇 AI 内容吧</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_list_page():
    with st.container(border=True):
        st.markdown("## 内容管理后台")
        st.caption("管理您生成的全部内容，支持搜索、筛选与删除")

        c1, c2, c3 = st.columns([4, 2, 1])
        with c1:
            st.text_input(
                "搜索关键词",
                placeholder="搜索标题或正文...",
                key="dash_keyword",
            )
        with c2:
            st.selectbox(
                "平台筛选",
                ["全部", "小红书", "抖音", "B站"],
                key="dash_platform",
            )
        with c3:
            st.markdown('<div style="height:1.75rem"></div>', unsafe_allow_html=True)
            st.button(
                "重置",
                use_container_width=True,
                key="dash_reset",
                type="secondary",
                on_click=_on_reset_filters,
            )

    keyword = (st.session_state.get("dash_keyword") or "").strip()
    platform_filter = st.session_state.get("dash_platform") or "全部"

    contents = search_contents(
        st.session_state.user_id,
        keyword,
        platform_filter,
    )

    # Show "返回" button when filters are active
    if keyword or platform_filter != "全部":
        rcol, _ = st.columns([1, 5])
        with rcol:
            st.button(
                "← 返回全部",
                use_container_width=True,
                key="dash_back_all",
                type="secondary",
                on_click=_on_reset_filters,
            )

    if st.session_state.pop("__deleted_flash__", False):
        st.success("删除成功")

    st.markdown(f"**共 {len(contents)} 条内容**")

    if not contents:
        _render_empty_state()
        return

    for item in contents:
        content_id, topic, platform_text, result, created_at = item

        with st.container(border=True):
            row_col, btn_col = st.columns([6, 2])

            with row_col:
                st.markdown(f"**{topic}**")
                st.markdown(
                    f"<span style='font-size:0.82rem;color:#94a3b8;'>{platform_text}　{created_at}</span>",
                    unsafe_allow_html=True,
                )

            with btn_col:
                vc, dc = st.columns(2)
                with vc:
                    st.markdown(
                        '<div style="display:flex;align-items:center;height:100%;">',
                        unsafe_allow_html=True,
                    )
                    st.button(
                        "详情",
                        key=f"full_{content_id}",
                        use_container_width=True,
                        on_click=_on_view_detail,
                        args=(content_id,),
                    )
                    st.markdown("</div>", unsafe_allow_html=True)
                with dc:
                    st.markdown(
                        '<div style="display:flex;align-items:center;height:100%;">',
                        unsafe_allow_html=True,
                    )
                    st.button(
                        "删除",
                        key=f"del_{content_id}",
                        use_container_width=True,
                        on_click=_on_delete,
                        args=(content_id,),
                    )
                    st.markdown("</div>", unsafe_allow_html=True)


def render_dashboard_page():
    placeholder = st.empty()
    with placeholder.container():
        if st.session_state.get("selected_content_detail") is not None:
            _render_full_record_detail()
        else:
            _render_list_page()
