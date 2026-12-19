"""Optional keyless fallback; fixed synthetic scenarios only."""

import streamlit as st

from yemen_customer_service.public_demo.server import SAMPLE_MESSAGE, SAMPLE_SUBJECT
from yemen_customer_service.public_demo.service import Capacity, DemoSession, perform
from yemen_customer_service.public_demo.settings import validate_environment

st.set_page_config(page_title="Public Customer Service MCP Demo", page_icon="🧪")
try:
    validate_environment()
except (ValueError, TypeError):
    st.error("Public demo configuration is unavailable.")
    st.stop()

locale = st.selectbox("Language / اللغة", ["English", "العربية"])
ar = locale == "العربية"


def text(en, arabic):
    return arabic if ar else en


st.title(text("Customer Service MCP — Public Demo", "خدمة العملاء MCP — عرض عام"))
st.warning(
    text(
        "SCRIPTED DEMO · Synthetic data only · No sign-in · No live AI model. "
        "Tickets are SIMULATED; no email is sent and no real support ticket is created.",
        "عرض مبرمج · بيانات مصطنعة فقط · دون تسجيل دخول · لا يوجد نموذج ذكاء اصطناعي مباشر. "
        "التذاكر محاكاة فقط؛ لا يُرسل بريد ولا تُنشأ تذكرة دعم حقيقية.",
    )
)
st.caption(
    text(
        "Choose a sample question below. Real MCP tools read fresh in-memory samples. "
        "No free-text entry, accounts, uploads or personal information are needed.",
        "اختر سؤالاً تجريبياً. تقرأ أدوات MCP الحقيقية بيانات مصطنعة في الذاكرة فقط. "
        "لا حاجة لنص حر أو حسابات أو ملفات أو معلومات شخصية.",
    )
)


@st.cache_resource
def shared_capacity():
    return Capacity()


if "_public_demo" not in st.session_state:
    st.session_state._public_demo = DemoSession()
state = st.session_state._public_demo


def execute(scenario):
    try:
        with st.spinner(text("Calling genuine MCP tools…", "جارٍ استدعاء أدوات MCP…")):
            perform(state, scenario, shared_capacity())
    except Exception:
        st.error(
            text(
                "Demo busy, action limit reached, or request unavailable. Try later. "
                "No external action or paid model call was made.",
                "العرض مشغول أو تم بلوغ الحد أو تعذر الطلب. حاول لاحقاً. "
                "لم يُنفّذ إجراء خارجي أو استدعاء مدفوع.",
            )
        )


labels = {
    "catalog": text("What products are available?", "ما المنتجات المتاحة؟"),
    "search": text("Find Example Headphones", "ابحث عن سماعات المثال"),
    "stock": text("Is Example Mouse in stock?", "هل فأرة المثال متوفرة؟"),
    "policies": text("What are the store policies?", "ما سياسات المتجر؟"),
    "order": text("Track synthetic order DEMO-100", "تتبع الطلب المصطنع DEMO-100"),
    "denied": text("Try a non-demo order (denied)", "جرّب طلباً خارج العرض (مرفوض)"),
    "ticket": text("Simulated support ticket", "تذكرة دعم محاكاة"),
}
for scenario, label in labels.items():
    if scenario != "ticket" and st.button(label, key=f"scenario_{scenario}"):
        execute(scenario)

if st.button(
    text("Prepare a SIMULATED ticket", "تحضير تذكرة محاكاة"),
    key="prepare_ticket",
    disabled=state.ticket_done,
):
    state.pending_ticket = True

if state.pending_ticket:
    st.subheader(text("SIMULATED ticket draft", "مسودة تذكرة محاكاة"))
    st.text(SAMPLE_SUBJECT)
    st.text(SAMPLE_MESSAGE)
    st.caption(text("Fixed synthetic sample; nothing will be sent.", "عينة مصطنعة؛ لن يُرسل شيء."))
    if st.button(text("Cancel", "إلغاء"), key="cancel_ticket"):
        state.pending_ticket = False
        st.rerun()
    if st.button(text("Confirm SIMULATED ticket", "تأكيد تذكرة المحاكاة"), key="confirm_ticket"):
        execute("ticket")
        if state.ticket_done:
            st.rerun()

for entry in state.history:
    with st.chat_message("user"):
        st.text(labels[entry["scenario"]])
    with st.chat_message("assistant"):
        if entry["scenario"] == "ticket":
            st.success(
                text(
                    "SIMULATED ONLY — DEMO-TICKET-001. No real ticket or email. "
                    "The in-memory record has already been discarded.",
                    "محاكاة فقط — DEMO-TICKET-001. لا تذكرة حقيقية ولا بريد. "
                    "حُذف السجل من الذاكرة بالفعل.",
                )
            )
        st.caption(
            text("Scripted response · genuine MCP results", "استجابة مبرمجة · نتائج MCP حقيقية")
        )
        for call in entry["calls"]:
            st.code(call["tool"], language=None)
            st.json(call["result"], expanded=True)

if st.button(text("Clear this demo session", "مسح جلسة العرض"), key="clear_demo"):
    # Clear content/consent, but do not reset the per-session usage allowance.
    state.history.clear()
    state.pending_ticket = False
    state.ticket_done = False
    st.rerun()
st.caption(
    text(
        "Disposable session: at most 20 actions, 12 recent results; global 60 actions/hour, "
        "one at a time. A refresh/disconnect or host restart may reset your walkthrough.",
        "جلسة مؤقتة: 20 إجراءً و12 نتيجة حديثة؛ عالمياً 60 إجراءً في الساعة وواحد في كل مرة. "
        "قد يؤدي التحديث أو انقطاع الاتصال أو إعادة التشغيل إلى إعادة ضبط العرض.",
    )
)
