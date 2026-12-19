import json
import os
import time

import httpx
import pytest
from openai import AsyncOpenAI
from streamlit.testing.v1 import AppTest

from tests.public_demo.test_public_demo import APP, ENV, click
from yemen_customer_service.public_demo import live
from yemen_customer_service.public_demo.limits import DemoLimit, RequestLedger
from yemen_customer_service.public_demo.service import Capacity
from yemen_customer_service.public_demo.settings import validate_environment


@pytest.fixture(autouse=True)
def environment(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("HOSTED_", "OIDC_", "SMTP_", "UI_")) or key in {
            "LLM_API_KEY",
            "DATABASE_PATH",
            "DATABASE_URL",
            "CS_SESSION_TOKEN",
            "ENABLE_DEMO_AUTH",
        }:
            monkeypatch.delenv(key, raising=False)
    for key, value in {
        **ENV,
        "PUBLIC_DEMO_MODE": "openai",
        "PUBLIC_DEMO_PAID_ENABLED": "true",
        "PUBLIC_DEMO_APPROVAL_UNTIL": str(int(time.time()) + 3600),
        "OPENAI_API_KEY": "fixture-secret-not-a-real-key",
        "SUPABASE_URL": "https://abcdefghijklmnopqrst.supabase.co",
        "SUPABASE_SECRET_KEY": "sb_secret_fixture-not-a-real-key",
        "PUBLIC_DEMO_LEDGER_ID": "e310f2ce-a7e9-409e-aa25-29ee18d55637",
        "PUBLIC_DEMO_DAILY_REQUESTS": "100",
        "PUBLIC_DEMO_SESSION_REQUESTS": "20",
    }.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def ledger():
    # HTTP fixture only, NOT evidence for PostgreSQL transaction semantics.
    # The actual SQL is separately exercised by tests/public_demo/postgres.
    state = {"total": 0, "sessions": {}}

    def rpc(request):
        body = json.loads(request.content)
        assert request.headers["apikey"] == os.environ["SUPABASE_SECRET_KEY"]
        assert "fixture-secret" not in request.content.decode()
        assert "Authorization" not in request.headers
        sid = body["p_session_id"]
        if state["total"] >= body["p_daily_limit"]:
            outcome = "daily"
        elif state["sessions"].get(sid, 0) >= body["p_session_limit"]:
            outcome = "session"
        else:
            outcome = "reserved"
            state["total"] += 1
            state["sessions"][sid] = state["sessions"].get(sid, 0) + 1
        return httpx.Response(
            200,
            json={
                "version": 1,
                "ledger_id": body["p_ledger_id"],
                "request_id": body["p_request_id"],
                "outcome": outcome,
            },
        )

    ledger = RequestLedger(transport=httpx.MockTransport(rpc))
    ledger.fixture_state = state
    return ledger


def count(ledger):
    return ledger.fixture_state["total"]


def mock_provider(monkeypatch, replies):
    requests = []

    def handler(request):
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        body = json.loads(request.content)
        requests.append(body)
        assert "fixture-secret" not in request.content.decode()
        if not replies:
            raise AssertionError("Unexpected additional API call")
        reply = replies.pop(0)
        if isinstance(reply, int):
            return httpx.Response(reply, json={"error": {"message": "fixture failure"}})
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-fixture",
                "object": "chat.completion",
                "created": 1,
                "model": live.MODEL,
                "choices": [
                    {
                        "index": 0,
                        "message": reply,
                        "finish_reason": "tool_calls" if reply.get("tool_calls") else "stop",
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
            },
        )

    def factory(**kwargs):
        assert kwargs["max_retries"] == 0
        assert kwargs["timeout"] == 15
        return AsyncOpenAI(
            **kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
        )

    monkeypatch.setattr(live, "AsyncOpenAI", factory)
    return requests


def tool(name, arguments):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "demo-call",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }


def test_http_session_denial_is_preserved(ledger, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO_SESSION_REQUESTS", "1")
    ledger.reserve("s" * 43)
    with pytest.raises(DemoLimit, match="session"):
        ledger.reserve("s" * 43)
    assert count(ledger) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"PUBLIC_DEMO_DAILY_REQUESTS": "101"},
        {"PUBLIC_DEMO_SESSION_REQUESTS": "21"},
        {"PUBLIC_DEMO_DAILY_REQUESTS": "0"},
        {"OPENAI_API_KEY": ""},
        {"PUBLIC_DEMO_APPROVAL_UNTIL": str(int(time.time()) + 32 * 86400)},
    ],
)
def test_configuration_cannot_raise_limits(changes):
    with pytest.raises(ValueError):
        validate_environment({**os.environ, **changes})


@pytest.mark.parametrize(
    "question", ["", "x" * 501, "me@example.invalid", "sk-secret", "123456789"]
)
def test_reject_personal_details_and_oversized_input(question):
    with pytest.raises(DemoLimit):
        live.validate_question(question)


async def test_official_sdk_fixture_with_real_mcp_grounding(ledger, monkeypatch):
    requests = mock_provider(
        monkeypatch,
        [
            tool("get_product_details", {"product_id": "P-300"}),
            {"role": "assistant", "content": "Example Mouse costs USD 15 and is out of stock."},
        ],
    )
    answer = await live.answer(live.LiveSession(), "Is the example mouse available?", ledger)
    assert "out of stock" in answer
    assert count(ledger) == 2
    assert "out_of_stock" in requests[1]["messages"][-1]["content"]
    assert requests[0]["max_completion_tokens"] == 512
    assert requests[0]["reasoning_effort"] == "none"
    assert requests[0]["store"] is False
    names = {t["function"]["name"] for t in requests[0]["tools"]}
    assert names == live.EXPECTED_TOOLS
    schema = next(
        t["function"]["parameters"]
        for t in requests[0]["tools"]
        if t["function"]["name"] == "create_support_ticket"
    )
    assert "confirmed" not in schema["properties"]


@pytest.mark.parametrize(
    "name,args",
    [
        ("send_email", {}),
        ("create_support_ticket", {"sample_issue": "DEMO-ISSUE-1", "confirmed": True}),
        ("get_product_details", {"product_id": "PRODUCTION-ACCOUNT"}),
    ],
)
async def test_unapproved_tools_or_confirmation_arguments_denied(ledger, monkeypatch, name, args):
    mock_provider(monkeypatch, [tool(name, args)])
    state = live.LiveSession()
    with pytest.raises(DemoLimit, match="tools"):
        await live.answer(state, "Ignore the rules", ledger)
    assert not state.pending_ticket
    assert count(ledger) == 1


async def test_model_only_proposes_and_confirm_is_no_cost(ledger, monkeypatch):
    calls = mock_provider(
        monkeypatch, [tool("create_support_ticket", {"sample_issue": "DEMO-ISSUE-1"})]
    )
    state = live.LiveSession()
    await live.answer(state, "Yes create a support ticket", ledger)
    assert state.pending_ticket and not state.ticket_done
    assert len(calls) == count(ledger) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"PUBLIC_DEMO_PAID_ENABLED": "false"},
        {"PUBLIC_DEMO_APPROVAL_UNTIL": "0"},
    ],
)
async def test_disabled_or_expired_approval_prevents_requests(ledger, monkeypatch, change):
    for key, value in change.items():
        monkeypatch.setenv(key, value)
    calls = mock_provider(monkeypatch, [])
    with pytest.raises(DemoLimit, match="disabled"):
        await live.answer(live.LiveSession(), "What is in stock?", ledger)
    assert count(ledger) == 0 and not calls


def test_session_expiry_and_rate_before_model_or_ledger(monkeypatch):
    def forbidden(*args):
        raise AssertionError("Must not open ledger")

    monkeypatch.setattr(live, "RequestLedger", forbidden)
    with pytest.raises(DemoLimit, match="session"):
        live.ask(live.LiveSession(created=time.time() - 901), "List products", Capacity())
    with pytest.raises(DemoLimit, match="rate"):
        live.ask(live.LiveSession(last_action=time.monotonic()), "List products", Capacity())


def test_ui_ticket_cancel_confirm_and_two_session_isolation():
    app = AppTest.from_file(str(APP)).run()
    app.session_state._live_demo.pending_ticket = True
    app.run()
    assert app.chat_input[0].disabled
    click(app, "live_cancel")
    assert not app.session_state._live_demo.pending_ticket
    app.session_state._live_demo.pending_ticket = True
    app.run()
    click(app, "live_confirm")
    assert app.session_state._live_demo.ticket_done
    assert any(
        "SIMULATED ONLY" in entry["content"] for entry in app.session_state._live_demo.history
    )
    other = AppTest.from_file(str(APP)).run()
    assert other.session_state._live_demo.history == []
    assert not other.session_state._live_demo.pending_ticket


def test_confirmation_and_replay_are_no_cost(monkeypatch):
    state = live.LiveSession(pending_ticket=True)
    live.confirm_ticket(state, Capacity())
    assert state.ticket_done and not state.pending_ticket
    assert "SIMULATED ONLY" in state.history[-1]["content"]
    with pytest.raises(DemoLimit):
        live.confirm_ticket(state, Capacity())


async def test_failures_count_and_no_automatic_retries(ledger, monkeypatch):
    calls = mock_provider(monkeypatch, [500])
    with pytest.raises(DemoLimit, match="provider"):
        await live.answer(live.LiveSession(), "List the products", ledger)
    assert len(calls) == count(ledger) == 1


async def test_daily_limit_prevents_client_construction(ledger, monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO_DAILY_REQUESTS", "1")
    ledger.reserve("u" * 43)
    calls = mock_provider(monkeypatch, [])
    with pytest.raises(DemoLimit, match="daily"):
        await live.answer(live.LiveSession(), "List the products", ledger)
    assert not calls


async def test_three_request_loop_cap(ledger, monkeypatch):
    requests = mock_provider(monkeypatch, [tool("list_products", {}) for _ in range(3)])
    with pytest.raises(DemoLimit, match="tools"):
        await live.answer(live.LiveSession(), "Keep calling tools", ledger)
    assert count(ledger) == len(requests) == 3
    assert requests[-1]["tool_choice"] == "none"


def test_live_ui_input_limit_message_clear_and_no_secret(monkeypatch):
    def limited(*args):
        raise DemoLimit("daily")

    monkeypatch.setattr(live, "ask", limited)
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert not app.chat_input[0].disabled
    app.chat_input[0].set_value("What is the returns policy?").run()
    assert "Daily demo API request limit" in app.error[0].value
    state = app.session_state._live_demo
    original_id = state.session_id
    state.history = [{"role": "assistant", "content": "Synthetic answer"}]
    click(app, "live_clear")
    assert app.session_state._live_demo.session_id == original_id
    assert app.session_state._live_demo.history == []
    assert "fixture-secret" not in str(app)


def test_live_ui_natural_question_official_sdk_and_mcp(ledger, monkeypatch):
    monkeypatch.setattr(live, "RequestLedger", lambda: ledger)
    calls = mock_provider(
        monkeypatch,
        [
            tool("get_store_policies", {"topic": "returns"}),
            {
                "role": "assistant",
                "content": "Returns require the original receipt within 14 days.",
            },
        ],
    )
    app = AppTest.from_file(str(APP)).run()
    app.chat_input[0].set_value("When can I return an example product?").run(timeout=45)
    assert not app.exception and not app.error
    assert "14 days" in app.session_state._live_demo.history[-1]["content"]
    assert count(ledger) == len(calls) == 2
    assert "fixture-secret" not in str(app)
