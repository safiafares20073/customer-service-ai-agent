"""Public-demo-only bilingual layout. Never render visitor/model text as markup."""

import re
from html import escape

import streamlit as st

NOTICES = {
    "ticket_ready": (
        "Your SIMULATED sample draft is ready below. Review it, then Confirm or Cancel.",
        "مسودة المحاكاة جاهزة أدناه. راجعها ثم اختر التأكيد أو الإلغاء.",
    ),
    "ticket_already": (
        "This sample ticket was already SIMULATED in this session. No real ticket exists.",
        "تمت محاكاة التذكرة في هذه الجلسة بالفعل. لا توجد تذكرة حقيقية.",
    ),
    "ticket_done": (
        "SIMULATED ONLY — DEMO-TICKET-001. No real support ticket was created; no email was sent.",
        "محاكاة فقط — DEMO-TICKET-001. لم تُنشأ تذكرة دعم حقيقية ولم يُرسل أي بريد.",
    ),
}


def text(en: str, ar: str, locale: str) -> str:
    if locale == "en":
        return en
    # Trusted interface copy only: isolate Latin identifiers/numbers from the RTL
    # sentence, rather than using a page-wide bidi override that reverses MCP/IDs.
    return re.sub(
        r"[A-Za-z0-9][A-Za-z0-9_.:+/-]*(?: [A-Za-z0-9_.:+/-]+)*",
        lambda m: "\u2066" + m[0] + "\u2069",
        ar,
    )


def notice(code: str, locale: str) -> str:
    return text(*NOTICES[code], locale)


def layout_css(locale: str) -> str:
    direction, alignment = ("rtl", "right") if locale == "ar" else ("ltr", "left")
    return f"""<style id="public-demo-direction">
    [data-testid="stAppViewContainer"], [data-testid="stMain"],
    [data-testid="stMainBlockContainer"], [data-testid="stBottom"],
    [data-testid="stBottomBlockContainer"], [data-testid="stChatMessageContent"],
    [data-testid="stChatInput"], [data-testid="stAlert"],
    [data-testid="stCaptionContainer"], [data-testid="stText"],
    [data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"],
    [data-baseweb="select"], [role="listbox"], [role="option"] {{
        direction: {direction}; text-align: {alignment};
    }}
    [data-testid="stMainBlockContainer"] {{max-width: 52rem; padding-top: 2rem;}}
    [data-testid="stMainBlockContainer"] h1 {{font-size: clamp(1.7rem, 4vw, 2.4rem);}}
    [data-testid="stChatMessage"] {{direction: {direction};}}
    [data-testid="stChatMessageContent"] {{min-width: 0;}}
    [data-testid="stChatInput"] textarea, [data-testid="stButton"] button,
    [data-testid="stSelectbox"] input {{
        direction: {direction}; text-align: {alignment};
    }}
    .demo-message {{white-space: pre-wrap; overflow-wrap: anywhere;
        unicode-bidi: plaintext; line-height: 1.8; text-align: {alignment};}}
    </style>"""


def render_header(*, scripted=False) -> str:
    locale = "en" if st.session_state.get("_demo_language") == "English" else "ar"
    st.set_page_config(
        page_title=text("Customer Service MCP Demo", "عرض خدمة العملاء", locale), page_icon="🧪"
    )
    st.markdown(layout_css(locale), unsafe_allow_html=True)  # fixed CSS, locale is whitelisted
    choice = st.selectbox(
        text("Language", "اللغة", locale), ["العربية", "English"], key="_demo_language"
    )
    locale = "ar" if choice == "العربية" else "en"
    st.title(
        text(
            "Customer Service AI + MCP — Public Demo",
            "مساعد خدمة العملاء بالذكاء الاصطناعي — MCP",
            locale,
        )
    )
    st.caption(
        text(
            "Public portfolio demo · Synthetic store · No sign-in",
            "عرض تجريبي عام · متجر مصطنع · دون تسجيل دخول",
            locale,
        )
    )
    return locale


def message_html(value: str, locale: str) -> str:
    direction = "rtl" if locale == "ar" else "ltr"
    # Only escaped TEXT crosses this boundary: no model HTML, Markdown, images,
    # links, scripts, CSS or attributes. Direction is chosen by trusted code only.
    return f'<div class="demo-message" dir="{direction}">{escape(value)}</div>'


def render_message(value: str, locale: str) -> None:
    st.html(message_html(value, locale))


def sample_draft(locale: str) -> tuple[str, str]:
    return (
        text(
            "DEMO: Example Headphones delivery question",
            "محاكاة: سؤال عن توصيل سماعات المثال",
            locale,
        ),
        text(
            "Synthetic sample only: please explain the example shipping policy.",
            "عينة مصطنعة فقط: يرجى توضيح سياسة الشحن التجريبية.",
            locale,
        ),
    )
