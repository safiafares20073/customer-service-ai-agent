import time

import pytest
from streamlit.testing.v1 import AppTest

from tests.public_demo.test_live import environment, ledger, mock_provider, tool  # noqa: F401
from tests.public_demo.test_public_demo import APP
from yemen_customer_service.public_demo import live
from yemen_customer_service.public_demo.presentation import layout_css, message_html, notice, text
from yemen_customer_service.public_demo.service import Capacity
from yemen_customer_service.public_demo.settings import paid_allowed


def test_arabic_default_and_full_language_switch_preserves_session():
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert app.selectbox[0].value == "العربية"
    assert "مساعد خدمة العملاء" in app.title[0].value
    assert "\u2066MCP\u2069" in app.title[0].value
    assert "محاكاة" in app.warning[0].value
    assert any("direction: rtl" in m.value for m in app.markdown)
    state = app.session_state._live_demo
    sid = state.session_id
    state.pending_ticket = True
    state.history = [{"role": "assistant", "content": "old text", "notice": "ticket_ready"}]
    app.run()
    assert any(b.label == "إلغاء" for b in app.button)
    assert "مسودة محاكاة" in app.subheader[0].value
    assert app.chat_input[0].disabled
    app.selectbox[0].select("English").run()
    assert not app.exception
    assert app.selectbox[0].label == "Language"
    assert "Customer Service AI + MCP" in app.title[0].value
    assert any("direction: ltr" in m.value for m in app.markdown)
    assert any(b.label == "Cancel" for b in app.button)
    assert any(b.label == "Confirm SIMULATED ticket" for b in app.button)
    assert "SIMULATED ticket draft" in app.subheader[0].value
    assert app.session_state._live_demo.session_id == sid
    assert app.session_state._live_demo.pending_ticket
    assert len(app.session_state._live_demo.history) == 1
    assert "Your SIMULATED sample draft" in notice("ticket_ready", "en")
    app.selectbox[0].select("العربية").run()
    assert app.selectbox[0].label == "اللغة"
    assert any("direction: rtl" in m.value for m in app.markdown)


@pytest.mark.parametrize("locale,direction", [("ar", "rtl"), ("en", "ltr")])
def test_direction_targets_title_notices_controls_chat_and_safe_text(locale, direction):
    css = layout_css(locale)
    for selector in (
        "stMainBlockContainer",
        "stAlert",
        "stChatInput",
        "stChatMessageContent",
        "stWidgetLabel",
        "stSelectbox",
        "stButton",
        'role="option"',
    ):
        assert selector in css
    assert f"direction: {direction}" in css
    html = message_html('</div><img src="https://evil.invalid"><script>bad()</script>', locale)
    assert f'dir="{direction}"' in html
    assert "&lt;img" in html and "<img" not in html and "<script" not in html
    assert "bidi-override" not in css
    assert text("MCP", "خدمة MCP", "ar") == "خدمة \u2066MCP\u2069"


@pytest.mark.parametrize(
    "locale,question,reply,language",
    [
        (
            "ar",
            "ما سياسة الإرجاع في المتجر التجريبي؟",
            "الإرجاع خلال 14 يوماً مع الإيصال الأصلي.",
            "Arabic",
        ),
        (
            "en",
            "What is the example returns policy?",
            "Returns within 14 days with a receipt.",
            "English",
        ),
    ],
)
async def test_language_and_genuine_mcp_receipt(
    request, monkeypatch, locale, question, reply, language
):
    quota = request.getfixturevalue("ledger")
    requests = mock_provider(
        monkeypatch,
        [tool("get_store_policies", {"topic": "returns"}), {"role": "assistant", "content": reply}],
    )
    state = live.LiveSession()
    assert await live.answer(state, question, quota, locale=locale) == reply
    assert "Respond in " + language in requests[0]["messages"][0]["content"]
    assert state.turn_tools == ["get_store_policies"]
    assert requests[-1]["max_completion_tokens"] == 512


def test_enabled_has_no_automatic_deadline(monkeypatch):
    for now in (0, 10**12):
        monkeypatch.setattr(time, "time", lambda now=now: now)
        assert paid_allowed()
    monkeypatch.setenv("PUBLIC_DEMO_PAID_ENABLED", "false")
    assert not paid_allowed()


def test_simulated_confirmation_is_localized_and_records_real_mcp_only():
    state = live.LiveSession(pending_ticket=True)
    live.confirm_ticket(state, Capacity(), locale="ar")
    assert state.history[-1]["notice"] == "ticket_done"
    assert state.history[-1]["tools"] == ["create_support_ticket"]
    assert "محاكاة فقط" in state.history[-1]["content"]
    assert "No real support ticket" in notice(state.history[-1]["notice"], "en")
