from pathlib import Path
import html
import json
import re
import uuid

import streamlit as st
import streamlit.components.v1 as components

from prompts.prompt import (
    XIAOHONGSHU_PROMPT,
    DOUYIN_PROMPT,
    BILIBILI_PROMPT,
)
from database.db import get_history, get_content_by_id
from services.auth_service import login, register, logout


SESSION_DEFAULTS = {
    "result": "",
    "score_result": "",
    "selected_history": None,
    "logged_in": False,
    "user_id": None,
    "username": "",
    "optimized_result": "",
    "operation_result": "",
    "has_generated": False,
    "has_analyzed": False,
    "has_operation": False,
    "current_content_id": None,
    "selected_content_detail": None,
    "dash_keyword": "",
    "dash_platform": "全部",
    "current_page": "内容生成",
}


def init_session_state():
    for key, value in SESSION_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def load_global_css():
    css_path = (
        Path(__file__).resolve().parent.parent / "styles" / "main.css"
    )
    css = css_path.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def get_platform_prompt(platform):
    if platform == "小红书":
        return XIAOHONGSHU_PROMPT
    if platform == "抖音":
        return DOUYIN_PROMPT
    if platform == "B站":
        return BILIBILI_PROMPT
    return ""


def render_login_page():
    _, mid, _ = st.columns([1, 6, 1])
    with mid:
        st.markdown(
            '<span class="login-anchor" aria-hidden="true"></span>',
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="login-glass-card">
              <div class="login-brand-wrap">
                <h1 class="login-title-main gradient-text">AI Content<br/>Operating System</h1>
                <p class="login-sub-main">AI驱动的新媒体内容生产系统</p>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            login_tab, register_tab = st.tabs(["登录", "注册"])

            with login_tab:
                username = st.text_input("用户名", key="login_username")
                password = st.text_input(
                    "密码", type="password", key="login_password"
                )

                if st.button(
                    "登录", key="login_btn", use_container_width=True
                ):
                    if login(username, password):
                        st.success("登录成功")
                        st.rerun()
                    else:
                        st.error("用户名或密码错误")

            with register_tab:
                reg_username = st.text_input("用户名", key="reg_username")
                reg_password = st.text_input(
                    "密码", type="password", key="reg_password"
                )

                if st.button(
                    "注册", key="reg_btn", use_container_width=True
                ):
                    if register(reg_username, reg_password):
                        st.success("注册成功，请登录")
                    else:
                        st.error("用户名已存在")


def render_sidebar_user():
    st.sidebar.markdown(
        """
        <div class="sidebar-logo">
          <span class="logo-mark">◆</span>
          <span>AI Content OS</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    name = html.escape(st.session_state.username or "")
    st.sidebar.markdown(
        f'<div class="sidebar-user-card">当前用户<br/><strong>{name}</strong></div>',
        unsafe_allow_html=True,
    )

    if st.sidebar.button("退出登录", use_container_width=True):
        logout()
        st.rerun()


def load_content_into_session(content_id):
    """Load a saved record into the content-generation workflow state."""
    row = get_content_by_id(st.session_state.user_id, content_id)
    if not row:
        return None
    st.session_state.current_content_id = content_id
    st.session_state.result = row["result"] or ""
    st.session_state.score_result = row.get("title_analysis") or ""
    st.session_state.operation_result = row.get("operation_advice") or ""
    st.session_state.optimized_result = row.get("optimized_content") or ""
    st.session_state.has_generated = bool((row["result"] or "").strip())
    st.session_state.has_analyzed = bool((row.get("title_analysis") or "").strip())
    st.session_state.has_operation = bool((row.get("operation_advice") or "").strip())
    return row


def open_content_detail(content_id):
    """Navigate to 内容管理 detail view (same as clicking 详情 in the list)."""
    st.session_state.selected_content_detail = int(content_id)
    st.session_state.current_page = "内容管理"
    st.session_state.selected_history = None
    load_content_into_session(content_id)


def render_sidebar_history():
    st.sidebar.title("历史记录")

    history = get_history(st.session_state.user_id)

    for index, item in enumerate(history):
        content_id, topic, _platform, _result, _created_at = item
        st.sidebar.button(
            topic,
            key=f"history_{content_id}_{index}",
            use_container_width=True,
            on_click=open_content_detail,
            args=(content_id,),
        )


_TAG_REGEX = re.compile(r"(?<![\w&])#([^\s#，。！？、,.\!\?]{1,30})")
_LIST_LINE_RE = re.compile(r"^(\d+\.\s|[-*+]\s)")


def _is_markdown_list_line(line: str) -> bool:
    """True for markdown list items (unordered or ordered)."""
    return bool(_LIST_LINE_RE.match(line.lstrip()))


def _is_primarily_tag_line(line: str) -> bool:
    """True when the line is mostly hashtags (not a markdown H1 title)."""
    s = line.strip()
    if not s or s.startswith("##"):
        return False
    tags = _TAG_REGEX.findall(s)
    if not tags:
        return False
    remainder = _TAG_REGEX.sub("", s)
    remainder = re.sub(r"[\s，、,;；：:]+", "", remainder)
    return not remainder or len(tags) >= 2


def _chip_sub(match: re.Match) -> str:
    return f'<span class="tag-chip">#{html.escape(match.group(1))}</span>'


def _decorate_tags(html_text: str) -> str:
    """Wrap leading-# hashtags as styled chips inside already-escaped HTML."""
    return _TAG_REGEX.sub(_chip_sub, html_text)


def parse_sections(markdown_text: str):
    """
    Split markdown by H2 headings (## title) into [(title, body), ...].

    Falls back to a single ("内容", text) tuple when there's no H2 heading,
    so the caller can always render at least one card.
    """
    text = (markdown_text or "").strip()
    if not text:
        return []

    pattern = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(text))

    if not matches:
        return [("内容", text)]

    sections = []
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append(("概述", preamble))

    for i, m in enumerate(matches):
        title = m.group(1).strip()
        body_start = m.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[body_start:body_end].strip()
        sections.append((title, body))

    return sections


def render_section_cards(markdown_text: str, key_prefix: str = "sec"):
    """Render a markdown blob as a set of glass section cards."""
    sections = parse_sections(markdown_text)
    if not sections:
        return

    for _idx, (title, body) in enumerate(sections):
        processed_body = _inject_tag_chips(body)
        st.markdown(
            f'<div class="section-card">'
            f'<div class="section-card-title gradient-text">{html.escape(title)}</div>'
            f'<div class="section-card-body">\n\n{processed_body}\n\n</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

    render_copy_card(
        markdown_text,
        key=f"{key_prefix}_copy",
        show_body=False,
        button_label="一键复制全文",
    )


def _inject_tag_chips(markdown_body: str) -> str:
    """
    Replace `#tag` tokens with styled chips on safe lines only.

    Streamlit markdown does not render raw HTML inside list items, so bullets
    that contain `#标签` must stay plain text. Paragraph / tag-only lines get chips.
    """
    lines = markdown_body.splitlines()
    out_lines = []
    for line in lines:
        stripped = line.lstrip()
        if _is_markdown_list_line(line):
            out_lines.append(line)
            continue
        if stripped.startswith("#") and not stripped.startswith("##"):
            if _is_primarily_tag_line(line):
                out_lines.append(_TAG_REGEX.sub(_chip_sub, line))
            else:
                out_lines.append(line)
            continue
        out_lines.append(_TAG_REGEX.sub(_chip_sub, line))
    return "\n".join(out_lines)


def render_copy_card(
    content,
    key="card",
    height=280,  # kept for backwards compatibility; ignored
    show_body: bool = True,
    button_label: str = "一键复制",
):
    """
    Render content as markdown inside a glass card, with a real working copy
    button (uses an iframe + clipboard API via components.v1.html).
    """
    text = content or ""

    if show_body:
        st.markdown('<div class="result-card">', unsafe_allow_html=True)
        st.markdown(_inject_tag_chips(text), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    payload = json.dumps(text, ensure_ascii=False)
    btn_id = f"copy-btn-{key}-{uuid.uuid4().hex[:6]}"
    components.html(
        f"""
        <div class="copy-btn-wrap">
          <button id="{btn_id}" class="copy-btn" type="button">
            <span class="copy-btn-icon">⧉</span>
            <span class="copy-btn-label">{html.escape(button_label)}</span>
          </button>
        </div>
        <style>
          .copy-btn-wrap {{ display:flex; justify-content:flex-end; }}
          .copy-btn {{
            cursor: pointer;
            padding: 0.45rem 1rem;
            border-radius: 10px;
            border: 1px solid rgba(99,102,241,0.45);
            background: linear-gradient(135deg, rgba(59,130,246,0.18), rgba(139,92,246,0.22));
            color: #e0e7ff;
            font-size: 0.85rem;
            font-weight: 600;
            transition: all 0.2s ease;
            display: inline-flex; align-items: center; gap: 0.4rem;
          }}
          .copy-btn:hover {{
            border-color: rgba(139,92,246,0.85);
            transform: translateY(-1px);
            box-shadow: 0 4px 14px rgba(99,102,241,0.35);
          }}
          .copy-btn.copied {{
            background: linear-gradient(135deg, rgba(34,197,94,0.25), rgba(16,185,129,0.30));
            border-color: rgba(34,197,94,0.7);
            color: #d1fae5;
          }}
          .copy-btn-icon {{ font-size: 0.95rem; }}
        </style>
        <script>
          (function() {{
            const btn = document.getElementById("{btn_id}");
            const text = {payload};
            const label = btn.querySelector(".copy-btn-label");
            const orig = label.textContent;
            btn.addEventListener("click", async () => {{
              try {{
                await navigator.clipboard.writeText(text);
              }} catch (e) {{
                const ta = document.createElement("textarea");
                ta.value = text;
                document.body.appendChild(ta);
                ta.select();
                document.execCommand("copy");
                document.body.removeChild(ta);
              }}
              btn.classList.add("copied");
              label.textContent = "已复制 ✓";
              setTimeout(() => {{
                btn.classList.remove("copied");
                label.textContent = orig;
              }}, 1800);
            }});
          }})();
        </script>
        """,
        height=60,
    )
