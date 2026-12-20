"""Anonymous OpenAI UI; secrets and durable counters stay server-side."""

import os
import runpy
from pathlib import Path

import streamlit as st

from yemen_customer_service.public_demo.settings import paid_allowed, validate_environment

try:
    validate_environment()
except (ValueError, TypeError):
    st.error("Public demo configuration is unavailable.")
    st.stop()

if os.getenv("PUBLIC_DEMO_MODE", "scripted") == "scripted":
    runpy.run_path(str(Path(__file__).with_name("scripted_app.py")), run_name="__main__")
    st.stop()

from yemen_customer_service.public_demo.limits import DemoLimit  # noqa: E402
from yemen_customer_service.public_demo.live import LiveSession, ask, confirm_ticket  # noqa: E402
from yemen_customer_service.public_demo.presentation import (  # noqa: E402
    notice,
    render_header,
    render_message,
    sample_draft,
)
from yemen_customer_service.public_demo.presentation import text as localized_text  # noqa: E402
from yemen_customer_service.public_demo.service import EXPECTED_TOOLS, Capacity  # noqa: E402

locale = render_header()


def text(en, arabic):
    return localized_text(en, arabic, locale)


st.warning(
    text(
        "Synthetic demo only. OpenAI generates answers and may make mistakes. "
        "Tickets are SIMULATED; no real ticket or email is created. No sign-in required.",
        "بيانات مصطنعة فقط. يولّد OpenAI الإجابات وقد يخطئ. "
        "التذاكر محاكاة فقط؛ لا تذكرة حقيقية ولا بريد. دون تسجيل دخول.",
    )
)
st.caption(
    text(
        "Your question and recent conversation are sent to OpenAI. Never enter real names, "
        "emails, account details, orders or secrets. "
        "Ask about Example products, policies or DEMO-100.",
        "يُرسل سؤالك والمحادثة الحديثة إلى OpenAI. لا تدخل أسماء أو بريداً أو حسابات أو طلبات "
        "حقيقية أو أسراراً. اسأل عن منتجات المثال وسياساته أو DEMO-100.",
    )
)


@st.cache_resource
def shared_capacity():
    return Capacity()


if "_live_demo" not in st.session_state:
    st.session_state._live_demo = LiveSession()
state = st.session_state._live_demo

MESSAGES = {
    "daily": (
        "Daily demo API request limit reached. Please return after 00:00 UTC.",
        "تم بلوغ الحد اليومي. يرجى العودة بعد منتصف الليل بتوقيت UTC.",
    ),
    "session": (
        "This session's request limit or 15-minute lifetime has been reached.",
        "بلغت الجلسة حد الطلبات أو انتهت مدتها (15 دقيقة).",
    ),
    "ledger": (
        "Usage-limit storage is unavailable or paused. Further OpenAI requests are blocked. "
        "Supabase may pause after a week of inactivity; the administrator must restore it.",
        "تخزين حدود الاستخدام غير متاح أو موقوف. أُوقفت طلبات OpenAI الإضافية. "
        "قد يتوقف Supabase بعد أسبوع خمول؛ يجب أن يعيده المشرف للعمل.",
    ),
    "disabled": (
        "Live chat is switched off by the administrator.",
        "المحادثة المباشرة معطلة من قِبل المشرف.",
    ),
    "privacy": (
        "Use synthetic examples only; remove personal details, links and secrets.",
        "استخدم أمثلة مصطنعة فقط واحذف المعلومات الشخصية والروابط والأسرار.",
    ),
    "rate": ("Please wait five seconds between questions.", "انتظر خمس ثوانٍ بين الأسئلة."),
    "input": ("Enter a question of 1–500 characters.", "أدخل سؤالاً من 1 إلى 500 حرف."),
    "pending": (
        "Review or cancel the pending SIMULATED ticket first.",
        "راجع تذكرة المحاكاة المعلقة أو ألغها أولاً.",
    ),
}


def execute(operation):
    try:
        with st.spinner(text("Working…", "جارٍ العمل…")):
            operation()
        return True
    except DemoLimit as exc:
        st.error(
            text(
                *MESSAGES.get(
                    exc.code,
                    (
                        "Demo unavailable. No automatic retry; "
                        "an API attempt may have been counted.",
                        "العرض غير متاح. لا إعادة تلقائية؛ ربما احتُسبت محاولة API.",
                    ),
                )
            )
        )
    except Exception:
        st.error(
            text(
                "Demo busy or unavailable. Try later; API attempts may count toward limits.",
                "العرض مشغول أو غير متاح. حاول لاحقاً؛ قد تُحتسب المحاولات ضمن الحد.",
            )
        )
    return False


if not paid_allowed():
    st.info(text(*MESSAGES["disabled"]))

for entry in state.history:
    with st.chat_message(entry["role"]):
        render_message(
            notice(entry["notice"], locale) if entry.get("notice") else entry["content"], locale
        )
        tools = [name for name in entry.get("tools", []) if name in EXPECTED_TOOLS]
        if tools:
            st.caption(
                text("MCP tools used: ", "أدوات MCP المستخدمة: ")
                + text(" · ".join(tools), " · ".join(tools))
            )

st.caption(text("Try a sample question", "جرّب سؤالاً عن البيانات المصطنعة"))
for label, prompt in (
    (
        text("Returns policy", "سياسة الإرجاع"),
        text("What is the example store's return policy?", "ما سياسة الإرجاع في المتجر التجريبي؟"),
    ),
    (
        text("Example Mouse stock", "توفر فأرة المثال"),
        text("Is Example Mouse P-300 in stock?", "هل فأرة المثال P-300 متوفرة؟"),
    ),
    (
        text("Simulate a support ticket", "محاكاة تذكرة دعم"),
        text(
            "Propose a simulated sample support ticket.",
            "أريد مسودة تذكرة دعم تجريبية للمحاكاة فقط.",
        ),
    ),
):
    if st.button(label, disabled=not paid_allowed() or state.pending_ticket):
        if execute(lambda prompt=prompt: ask(state, prompt, shared_capacity(), locale=locale)):
            st.rerun()

question = st.chat_input(
    text("Ask about the synthetic demo…", "اسأل عن العرض المصطنع…"),
    max_chars=500,
    disabled=not paid_allowed() or state.pending_ticket,
)
if question and execute(lambda: ask(state, question, shared_capacity(), locale=locale)):
    st.rerun()

if state.pending_ticket:
    st.subheader(text("SIMULATED ticket draft — fixed sample", "مسودة محاكاة — عينة ثابتة"))
    subject, message = sample_draft(locale)
    render_message(subject, locale)
    render_message(message, locale)
    st.caption(
        text(
            "Fixed synthetic sample only. Confirming sends no email and creates no real ticket.",
            "عينة مصطنعة ثابتة فقط. التأكيد لا يرسل بريداً ولا ينشئ تذكرة حقيقية.",
        )
    )
    if st.button(text("Cancel", "إلغاء"), key="live_cancel"):
        state.pending_ticket = False
        st.rerun()
    if st.button(text("Confirm SIMULATED ticket", "تأكيد تذكرة المحاكاة"), key="live_confirm"):
        if execute(lambda: confirm_ticket(state, shared_capacity(), locale=locale)):
            st.rerun()

if st.button(text("Clear conversation", "مسح المحادثة"), key="live_clear"):
    state.history.clear()
    state.pending_ticket = False
    st.rerun()  # Do NOT replace identity or reset request counters.
st.caption(
    text(
        "At most 20 API attempts/session, 100/day shared across visitors, 3/question, "
        "512 output tokens/request; lower configured limits may apply. No automatic retries.",
        "حتى 20 محاولة API للجلسة و100 يومياً لجميع الزوار و3 للسؤال و512 رمز إخراج للطلب. "
        "قد تُطبّق حدود أقل. لا إعادة تلقائية.",
    )
)
