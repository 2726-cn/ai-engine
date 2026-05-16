import os
from typing import Iterator

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

from prompts.prompt import (
    SYSTEM_PROMPT,
    TITLE_SCORE_PROMPT,
    CONTENT_OPTIMIZE_PROMPT,
    OPERATION_SUGGEST_PROMPT,
)

load_dotenv()

_client = None


def _cfg(key: str, default: str = "") -> str:
    """Read config from env (.env locally) or Streamlit Cloud secrets."""
    val = os.getenv(key)
    if val:
        return val
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


def _model() -> str:
    return _cfg("OPENAI_MODEL", "deepseek-chat")


def get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=_cfg("OPENAI_API_KEY"),
            base_url=_cfg("OPENAI_BASE_URL") or None,
        )
    return _client


# ---------- Non-streaming (legacy, kept for history rendering) ----------

def _chat(system_prompt: str, user_content: str) -> str:
    try:
        response = get_client().chat.completions.create(
            model=_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        )
        return response.choices[0].message.content or ""
    except OpenAIError as e:
        return f"[AI 调用失败] {type(e).__name__}: {e}"
    except Exception as e:  # network / unknown
        return f"[AI 调用异常] {e}"


def _build_generate_prompt(topic, platform, audience, style, platform_prompt):
    return f"""平台策略：
{platform_prompt}

活动主题：{topic}
发布平台：{platform}
用户群体：{audience}
内容风格：{style}
"""


def generate_content(topic, platform, audience, style, platform_prompt):
    return _chat(
        SYSTEM_PROMPT,
        _build_generate_prompt(topic, platform, audience, style, platform_prompt),
    )


def analyze_title(content, platform="小红书"):
    # Inject platform into the prompt template
    prompt = TITLE_SCORE_PROMPT.replace("{platform}", platform)
    return _chat(prompt, content)


def _build_optimize_prompt(content, title_analysis, operation_advice):
    return CONTENT_OPTIMIZE_PROMPT.replace("{original_content}", content or "")\
        .replace("{title_analysis}", title_analysis or "（暂无标题分析结果）")\
        .replace("{operation_advice}", operation_advice or "（暂无运营建议结果）")


def optimize_content(content, title_analysis="", operation_advice=""):
    return _chat(
        _build_optimize_prompt(content, title_analysis, operation_advice),
        content,
    )


def _build_operation_prompt(content, title_analysis):
    return OPERATION_SUGGEST_PROMPT.replace("{content}", content or "")\
        .replace("{title_analysis}", title_analysis or "（暂无标题分析结果）")


def operation_advice(content, title_analysis=""):
    prompt = _build_operation_prompt(content, title_analysis)
    return _chat(prompt, content)


# ---------- Streaming ----------

def _chat_stream(system_prompt: str, user_content: str) -> Iterator[str]:
    """Yield text deltas from the model. On error, yield a single error string."""
    try:
        stream = get_client().chat.completions.create(
            model=_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            stream=True,
        )
        for chunk in stream:
            try:
                delta = chunk.choices[0].delta
                piece = getattr(delta, "content", None)
            except Exception:
                piece = None
            if piece:
                yield piece
    except OpenAIError as e:
        yield f"\n\n[AI 调用失败] {type(e).__name__}: {e}"
    except Exception as e:
        yield f"\n\n[AI 调用异常] {e}"


def generate_content_stream(topic, platform, audience, style, platform_prompt) -> Iterator[str]:
    yield from _chat_stream(
        SYSTEM_PROMPT,
        _build_generate_prompt(topic, platform, audience, style, platform_prompt),
    )


def analyze_title_stream(content, platform="小红书") -> Iterator[str]:
    prompt = TITLE_SCORE_PROMPT.replace("{platform}", platform)
    yield from _chat_stream(prompt, content)


def optimize_content_stream(content, title_analysis="", operation_advice="") -> Iterator[str]:
    yield from _chat_stream(
        _build_optimize_prompt(content, title_analysis, operation_advice),
        content,
    )


def operation_advice_stream(content, title_analysis="") -> Iterator[str]:
    prompt = _build_operation_prompt(content, title_analysis)
    yield from _chat_stream(prompt, content)
