import time

import streamlit as st

from database.db import save_content, update_content_results
from services.ai_service import (
    generate_content_stream,
    analyze_title_stream,
    optimize_content_stream,
    operation_advice_stream,
)
from utils.helpers import (
    get_platform_prompt,
    render_section_cards,
)


# ---------- streaming runner ----------

def _stream_to_placeholder(stream_iter, placeholder, status_placeholder=None):
    """Drain a text-chunk iterator, painting the buffer to a Streamlit
    placeholder with a typewriter cursor. Returns the full buffer."""
    buffer = ""
    started = False
    last_paint = 0.0
    chunk_count = 0

    if status_placeholder is not None:
        status_placeholder.markdown(
            '<div class="ai-status">正在连接 AI 模型 · DeepSeek-Chat …</div>',
            unsafe_allow_html=True,
        )

    for piece in stream_iter:
        if not started:
            started = True
            if status_placeholder is not None:
                status_placeholder.markdown(
                    '<div class="ai-status ai-status-live">'
                    'AI 正在思考与生成 <span class="cursor-blink">▍</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )
        buffer += piece
        chunk_count += 1
        now = time.time()
        # throttle: paint at most every ~40ms or every 4 chunks to avoid flicker
        if now - last_paint > 0.04 or chunk_count % 4 == 0:
            placeholder.markdown(
                f'<div class="result-card streaming-card">{_escape_safe(buffer)}'
                '<span class="cursor-blink">▍</span></div>',
                unsafe_allow_html=True,
            )
            last_paint = now

    placeholder.empty()
    if status_placeholder is not None:
        status_placeholder.empty()

    return buffer


def _escape_safe(text: str) -> str:
    """Render the streaming buffer as preserved-whitespace text (no markdown)."""
    import html as _html
    return (
        '<pre class="streaming-pre">'
        + _html.escape(text)
        + "</pre>"
    )


# ---------- page ----------

def render_generate_page():
    with st.container(border=True):
        st.markdown("##### 创作参数")
        topic = st.text_input("活动主题")
        platform = st.selectbox("发布平台", ["小红书", "抖音", "B站"])
        audience = st.text_input("用户群体")
        style = st.selectbox("内容风格", ["专业", "种草", "搞笑", "情绪化"])

        platform_prompt = get_platform_prompt(platform)

        status_placeholder = st.empty()
        stream_placeholder = st.empty()

        generating = st.session_state.get("generating", False)

        if st.button(
            "生成内容",
            use_container_width=False,
            key="gen_btn",
            disabled=generating,
        ):
            if not topic.strip():
                st.warning("请先填写活动主题")
            else:
                st.session_state.generating = True
                try:
                    buffer = _stream_to_placeholder(
                        generate_content_stream(
                            topic, platform, audience, style, platform_prompt
                        ),
                        stream_placeholder,
                        status_placeholder,
                    )
                finally:
                    st.session_state.generating = False

                st.session_state.result = buffer
                st.session_state.has_generated = True
                st.session_state.has_analyzed = False
                st.session_state.has_operation = False
                st.session_state.score_result = ""
                st.session_state.operation_result = ""
                st.session_state.optimized_result = ""
                new_id = save_content(
                    st.session_state.user_id,
                    topic,
                    platform,
                    audience,
                    style,
                    buffer,
                )
                st.session_state.current_content_id = new_id
                st.toast("生成完成", icon="✅")
                st.rerun()

    if st.session_state.result:
        with st.container(border=True):
            st.markdown("## 生成结果")
            render_section_cards(st.session_state.result, key_prefix="gen")

            st.divider()
            st.markdown("### AI 内容优化工作流")
            st.caption("① 生成内容 → ② 分析标题 / 运营建议 → ③ 一键爆款优化")

            can_analyze = st.session_state.has_generated
            can_optimize = (
                st.session_state.has_analyzed
                or st.session_state.has_operation
            )

            col1, col2, col3 = st.columns(3)

            analyze_status = st.empty()
            analyze_stream = st.empty()
            operation_status = st.empty()
            operation_stream = st.empty()
            optimize_status = st.empty()
            optimize_stream = st.empty()

            with col1:
                if st.button(
                    "分析标题质量",
                    disabled=not can_analyze,
                    use_container_width=True,
                    key="btn_analyze",
                ):
                    _platform = platform
                    if st.session_state.get("selected_history"):
                        _platform = st.session_state.selected_history.get("platform", platform)
                    buffer = _stream_to_placeholder(
                        analyze_title_stream(st.session_state.result, _platform),
                        analyze_stream,
                        analyze_status,
                    )
                    st.session_state.score_result = buffer
                    st.session_state.has_analyzed = True
                    if st.session_state.get("current_content_id"):
                        update_content_results(
                            st.session_state.current_content_id,
                            st.session_state.user_id,
                            title_analysis=buffer,
                        )
                    st.rerun()

            with col2:
                if st.button(
                    "AI 运营建议",
                    disabled=not can_analyze,
                    use_container_width=True,
                    key="btn_operation",
                ):
                    buffer = _stream_to_placeholder(
                        operation_advice_stream(
                            st.session_state.result,
                            st.session_state.score_result,
                        ),
                        operation_stream,
                        operation_status,
                    )
                    st.session_state.operation_result = buffer
                    st.session_state.has_operation = True
                    if st.session_state.get("current_content_id"):
                        update_content_results(
                            st.session_state.current_content_id,
                            st.session_state.user_id,
                            operation_advice=buffer,
                        )
                    st.rerun()

            with col3:
                if st.button(
                    "一键爆款优化",
                    disabled=not can_optimize,
                    use_container_width=True,
                    key="btn_optimize",
                ):
                    buffer = _stream_to_placeholder(
                        optimize_content_stream(
                            st.session_state.result,
                            st.session_state.score_result,
                            st.session_state.operation_result,
                        ),
                        optimize_stream,
                        optimize_status,
                    )
                    st.session_state.optimized_result = buffer
                    if st.session_state.get("current_content_id"):
                        update_content_results(
                            st.session_state.current_content_id,
                            st.session_state.user_id,
                            optimized_content=buffer,
                        )
                    st.rerun()

            # ---------- Three separate result boxes ----------
            if st.session_state.score_result:
                st.markdown("---")
                st.markdown("#### 📊 标题质量分析")
                render_section_cards(
                    st.session_state.score_result,
                    key_prefix="score",
                )

            if st.session_state.operation_result:
                st.markdown("---")
                st.markdown("#### 📋 AI 运营建议")
                render_section_cards(
                    st.session_state.operation_result,
                    key_prefix="op",
                )

            if st.session_state.optimized_result:
                st.markdown("---")
                st.markdown(
                    '<div class="opt-header">'
                    '<span class="opt-header-icon">✦</span>'
                    ' <span class="opt-header-text">一键爆款优化结果</span>'
                    "</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    '<div class="optimize-result-box">',
                    unsafe_allow_html=True,
                )
                render_section_cards(
                    st.session_state.optimized_result,
                    key_prefix="opt",
                )
                st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.selected_history:
        with st.container(border=True):
            st.markdown("## 历史记录详情")
            st.write(f"时间：{st.session_state.selected_history['time']}")
            st.write(f"平台：{st.session_state.selected_history['platform']}")
            render_section_cards(
                st.session_state.selected_history["result"],
                key_prefix="history",
            )
