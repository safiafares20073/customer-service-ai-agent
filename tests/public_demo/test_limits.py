import json
import os

import httpx
import pytest

from tests.public_demo.test_live import environment, mock_provider  # noqa: F401
from yemen_customer_service.public_demo import live
from yemen_customer_service.public_demo.limits import DemoLimit, RequestLedger
from yemen_customer_service.public_demo.settings import validate_environment


def response_for(request, **overrides):
    body = json.loads(request.content)
    return {
        "version": 1,
        "ledger_id": body["p_ledger_id"],
        "request_id": body["p_request_id"],
        "outcome": "reserved",
        **overrides,
    }


@pytest.mark.parametrize(
    "failure",
    [
        "paused",
        "forbidden",
        "missing",
        "timeout",
        "json",
        "redirect",
        "binding",
        "request",
        "version",
        "unknown",
    ],
)
async def test_storage_failure_blocks_openai_without_retry(monkeypatch, failure):
    rpc_calls = []

    def rpc(request):
        rpc_calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("Uncertain reservation", request=request)
        if failure in {"paused", "forbidden", "missing"}:
            return httpx.Response({"paused": 503, "forbidden": 403, "missing": 404}[failure])
        if failure == "redirect":
            return httpx.Response(307, headers={"Location": "https://untrusted.invalid"})
        if failure == "json":
            return httpx.Response(200, content=b"not json")
        changes = {
            "binding": {"ledger_id": "wrong-ledger"},
            "request": {"request_id": "wrong-request"},
            "version": {"version": True},
            "unknown": {"outcome": "unavailable"},
        }
        return httpx.Response(200, json=response_for(request, **changes[failure]))

    ledger = RequestLedger(transport=httpx.MockTransport(rpc))
    paid_calls = mock_provider(monkeypatch, [])
    with pytest.raises(DemoLimit, match="ledger"):
        await live.answer(live.LiveSession(), "What is available?", ledger)
    assert len(rpc_calls) == 1
    assert not paid_calls
    assert "fixture-secret" not in str(rpc_calls[0].content)
    assert not hasattr(ledger, "initialize") and not hasattr(ledger, "path")


def test_server_only_rpc_payload_and_fresh_reservation_ids(monkeypatch):
    requests = []

    def rpc(request):
        assert request.method == "POST"
        assert str(request.url) == os.environ["SUPABASE_URL"] + "/rest/v1/rpc/reserve_demo_request"
        body = json.loads(request.content)
        requests.append(body)
        assert set(body) == {
            "p_ledger_id",
            "p_session_id",
            "p_request_id",
            "p_daily_limit",
            "p_session_limit",
        }
        return httpx.Response(200, json=response_for(request))

    transport = httpx.MockTransport(rpc)
    RequestLedger(transport=transport).reserve("s" * 43)
    RequestLedger(transport=transport).reserve("s" * 43)  # fresh process/client, same remote ledger
    assert requests[0]["p_ledger_id"] == requests[1]["p_ledger_id"]
    assert requests[0]["p_request_id"] != requests[1]["p_request_id"]


@pytest.mark.parametrize(
    "changes",
    [
        {"SUPABASE_URL": "http://abcdefghijklmnopqrst.supabase.co"},
        {"SUPABASE_URL": "https://untrusted.invalid"},
        {"SUPABASE_URL": "https://abcdefghijklmnopqrst.supabase.co/path"},
        {"SUPABASE_SECRET_KEY": ""},
        {"SUPABASE_SECRET_KEY": "sb_publishable_not-server-secret"},
        {"PUBLIC_DEMO_LEDGER_ID": ""},
        {"PUBLIC_DEMO_LEDGER_ID": "not-a-uuid"},
    ],
)
def test_storage_settings_fail_closed(changes):
    with pytest.raises(ValueError):
        validate_environment({**os.environ, **changes})


def test_pause_message_is_visible(monkeypatch):
    from streamlit.testing.v1 import AppTest

    from tests.public_demo.test_public_demo import APP

    def unavailable(*args, **kwargs):
        raise DemoLimit("ledger")

    monkeypatch.setattr(live, "ask", unavailable)
    app = AppTest.from_file(str(APP)).run()
    app.selectbox[0].select("English").run()
    app.chat_input[0].set_value("What is in stock?").run()
    assert "Further OpenAI requests are blocked" in app.error[0].value
    assert "week of inactivity" in app.error[0].value
    assert "fixture-secret" not in str(app)


async def test_pause_then_restore_requires_new_successful_reservation(monkeypatch):
    state = {"paused": True, "posts": 0}

    def rpc(request):
        state["posts"] += 1
        if state["paused"]:
            return httpx.Response(503)
        return httpx.Response(200, json=response_for(request))

    ledger = RequestLedger(transport=httpx.MockTransport(rpc))
    calls = mock_provider(monkeypatch, [{"role": "assistant", "content": "Synthetic demo only."}])
    session = live.LiveSession()
    with pytest.raises(DemoLimit, match="ledger"):
        await live.answer(session, "What can you demonstrate?", ledger)
    assert not calls
    state["paused"] = False  # fixture for administrator restoring the SAME database
    assert await live.answer(session, "What can you demonstrate?", ledger) == "Synthetic demo only."
    assert len(calls) == 1 and state["posts"] == 2


async def test_storage_failure_blocks_tool_followup_without_extra_openai_call(monkeypatch):
    from tests.public_demo.test_live import tool

    posts = []

    def rpc(request):
        posts.append(request)
        if len(posts) > 1:
            raise httpx.ReadTimeout("uncertain", request=request)
        return httpx.Response(200, json=response_for(request))

    calls = mock_provider(monkeypatch, [tool("list_products", {})])
    ledger = RequestLedger(transport=httpx.MockTransport(rpc))
    with pytest.raises(DemoLimit, match="ledger"):
        await live.answer(live.LiveSession(), "What products are available?", ledger)
    assert len(posts) == 2 and len(calls) == 1


async def test_manual_disable_during_reservation_prevents_openai(monkeypatch):
    def rpc(request):
        monkeypatch.setenv("PUBLIC_DEMO_PAID_ENABLED", "false")
        return httpx.Response(200, json=response_for(request))

    ledger = RequestLedger(transport=httpx.MockTransport(rpc))
    calls = mock_provider(monkeypatch, [])
    with pytest.raises(DemoLimit, match="disabled"):
        await live.answer(live.LiveSession(), "What can you demonstrate?", ledger)
    assert not calls
