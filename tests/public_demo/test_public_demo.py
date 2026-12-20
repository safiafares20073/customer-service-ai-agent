import asyncio
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from yemen_customer_service.public_demo import service
from yemen_customer_service.public_demo.server import SampleDatabase, build_server
from yemen_customer_service.public_demo.service import Capacity, DemoSession, DemoUnavailable
from yemen_customer_service.public_demo.settings import validate_environment

ENV = {"PUBLIC_DEMO": "true", "APP_ENV": "public-demo", "PUBLIC_DEMO_MODE": "scripted"}
APP = Path(__file__).resolve().parents[2] / "src/yemen_customer_service/public_demo/app.py"


@pytest.fixture(autouse=True)
def demo_environment(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("HOSTED_", "OIDC_", "SMTP_")) or key in {
            "OPENAI_API_KEY",
            "LLM_API_KEY",
            "DATABASE_PATH",
            "DATABASE_URL",
            "CS_SESSION_TOKEN",
            "UI_PROVIDER",
            "UI_CUSTOMER_ID",
            "UI_PAID_APPROVED",
            "ENABLE_DEMO_AUTH",
            "SUPABASE_URL",
            "SUPABASE_SECRET_KEY",
            "PUBLIC_DEMO_LEDGER_ID",
            "PUBLIC_DEMO_PAID_ENABLED",
            "PUBLIC_DEMO_APPROVAL_UNTIL",
            "PUBLIC_DEMO_DAILY_REQUESTS",
            "PUBLIC_DEMO_SESSION_REQUESTS",
        }:
            monkeypatch.delenv(key, raising=False)
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)


@pytest.mark.parametrize(
    "override",
    [
        {"PUBLIC_DEMO": "false"},
        {"PUBLIC_DEMO": ""},
        {"APP_ENV": "development"},
        {"APP_ENV": "production"},
        {"PUBLIC_DEMO_MODE": "unapproved"},
        {"ENABLE_DEMO_AUTH": "true"},
        {"UI_PROVIDER": "fixture"},
        {"UI_PROVIDER": "openai"},
        {"OPENAI_API_KEY": "not-a-real-key"},
        {"LLM_API_KEY": "not-a-real-key"},
        {"DATABASE_PATH": "production.sqlite3"},
        {"DATABASE_URL": "sqlite:///production.sqlite3"},
        {"HOSTED_DATA_DIR": "/private"},
        {"OIDC_CLIENT_SECRET": "not-a-real-secret"},
        {"SMTP_HOST": "mail.invalid"},
        {"CS_SESSION_TOKEN": "not-a-real-token"},
        {"PORT": "80"},
        {"PORT": "18012"},
    ],
)
def test_fail_closed_configuration(override):
    with pytest.raises(ValueError):
        validate_environment({**ENV, **override})


def test_explicit_opt_in_and_defaults():
    assert validate_environment(ENV) == 10000
    with pytest.raises(ValueError):
        validate_environment({})


def test_production_settings_do_not_accept_public_mode():
    from yemen_customer_service.hosting.settings import Settings

    with pytest.raises(ValueError, match="requires production"):
        Settings.load()


async def test_memory_only_seven_tools_confirmation_and_replay(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    db = SampleDatabase()
    try:
        server = build_server(db)
        assert {tool.name for tool in await server.list_tools()} == service.EXPECTED_TOOLS

        async def call(name, **arguments):
            result = await server.call_tool(name, arguments)
            assert not result.isError
            return result.structuredContent

        denied = await call("create_support_ticket", sample_issue="DEMO-ISSUE-1")
        assert denied["error"] == "CONFIRMATION_REQUIRED"
        with db.connect() as conn:
            assert conn.execute("SELECT count(*) FROM simulated_tickets").fetchone()[0] == 0
        first = await call("create_support_ticket", sample_issue="DEMO-ISSUE-1", confirmed=True)
        second = await call("create_support_ticket", sample_issue="DEMO-ISSUE-1", confirmed=True)
        assert first == second
        assert first["status"] == "simulated" and first["simulated"] is True
        assert first["ticket_id"].startswith("DEMO-")
        with db.connect() as conn:
            assert conn.execute("PRAGMA database_list").fetchone()[2] == ""
            assert conn.execute("SELECT count(*) FROM simulated_tickets").fetchone()[0] == 1
            assert conn.execute("SELECT count(*) FROM tickets").fetchone()[0] == 0
            assert conn.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
        assert (await call("verify_order_access", order_id="REAL-123"))["authorized"] is False
        assert (await call("get_order_status", order_id="REAL-123"))["error"] == "DEMO_ORDER_ONLY"
        assert (await call("get_order_status", order_id="DEMO-100"))["status"] == "shipped"
        invalid = await server.call_tool(
            "create_support_ticket", {"sample_issue": "real customer text", "confirmed": True}
        )
        assert invalid.isError
        assert list(tmp_path.iterdir()) == []
    finally:
        db.close()
    fresh = SampleDatabase()
    try:
        with fresh.connect() as conn:
            assert conn.execute("SELECT count(*) FROM simulated_tickets").fetchone()[0] == 0
    finally:
        fresh.close()


@pytest.mark.parametrize("scenario", service.SCENARIOS)
async def test_real_mcp_subprocess_scenarios(scenario, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    results = await service.run_scenario(scenario)
    assert 1 <= len(results) <= 2
    assert [item["tool"] for item in results] == [name for name, _ in service.SCENARIOS[scenario]]
    if scenario == "stock":
        assert results[0]["result"]["availability"] == "out_of_stock"
    if scenario == "ticket":
        assert results[0]["result"]["simulated"] is True
    assert list(tmp_path.iterdir()) == []


def test_shared_capacity_limits():
    clock = [0.0]
    capacity = Capacity(clock=lambda: clock[0])
    capacity.acquire()
    with pytest.raises(DemoUnavailable):
        capacity.acquire()
    capacity.release()
    for _ in range(59):
        capacity.acquire()
        capacity.release()
    with pytest.raises(DemoUnavailable):
        capacity.acquire()
    clock[0] = 3600
    capacity.acquire()
    capacity.release()


def test_session_limits_confirmation_history_and_failure_release(monkeypatch):
    now = [time.monotonic()]
    monkeypatch.setattr(service.time, "monotonic", lambda: now[0])

    async def scripted(scenario):
        return [{"tool": "test", "result": {"simulated": True}}]

    monkeypatch.setattr(service, "run_scenario", scripted)
    state, capacity = DemoSession(), Capacity(clock=lambda: now[0])
    with pytest.raises(DemoUnavailable):
        service.perform(state, "ticket", capacity)
    state.pending_ticket = True
    service.perform(state, "ticket", capacity)
    assert state.ticket_done and not state.pending_ticket
    with pytest.raises(DemoUnavailable):
        service.perform(state, "ticket", capacity)
    with pytest.raises(DemoUnavailable):
        service.perform(state, "catalog", capacity)
    for _ in range(19):
        now[0] += 2
        service.perform(state, "catalog", capacity)
    assert state.actions == 20 and len(state.history) == 12
    now[0] += 2
    with pytest.raises(DemoUnavailable):
        service.perform(state, "catalog", capacity)

    async def fail(scenario):
        raise RuntimeError("test failure")

    monkeypatch.setattr(service, "run_scenario", fail)
    with pytest.raises(RuntimeError):
        service.perform(DemoSession(), "catalog", capacity)
    capacity.acquire()  # failure does not leak the one-operation slot
    capacity.release()


def click(app, key):
    return next(button for button in app.button if button.key == key).click().run(timeout=45)


def test_ui_anonymous_cancel_confirm_clear_and_isolation(monkeypatch):
    calls = []

    async def fake(scenario):
        calls.append(scenario)
        return [{"tool": "create_support_ticket", "result": {"simulated": True}}]

    monkeypatch.setattr(service, "run_scenario", fake)
    app = AppTest.from_file(str(APP)).run()
    app.selectbox[0].select("English").run()
    assert not app.exception
    assert not app.text_input and not app.chat_input
    assert "SCRIPTED DEMO" in app.warning[0].value
    assert not any("Sign in" in b.label for b in app.button)
    click(app, "prepare_ticket")
    assert app.session_state._public_demo.pending_ticket
    click(app, "cancel_ticket")
    assert not app.session_state._public_demo.pending_ticket
    assert calls == []
    click(app, "prepare_ticket")
    click(app, "confirm_ticket")
    assert calls == ["ticket"]
    assert "SIMULATED ONLY" in app.success[0].value
    assert next(b for b in app.button if b.key == "prepare_ticket").disabled
    other = AppTest.from_file(str(APP)).run()
    assert other.session_state._public_demo.history == []
    click(app, "clear_demo")
    assert app.session_state._public_demo.history == []
    assert app.session_state._public_demo.actions == 1
    app.selectbox[0].select("العربية").run()
    assert "عرض مبرمج" in app.warning[0].value


def test_ui_actual_mcp_result():
    app = AppTest.from_file(str(APP)).run()
    click(app, "scenario_stock")
    assert not app.exception
    result = app.session_state._public_demo.history[0]["calls"][0]["result"]
    assert result["availability"] == "out_of_stock"


async def test_action_deadline(monkeypatch):
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def stuck(params):
        await asyncio.sleep(1)
        yield

    monkeypatch.setattr(service, "protocol_session", stuck)
    monkeypatch.setattr(service, "ACTION_TIMEOUT", 0.01)
    with pytest.raises(TimeoutError):
        await service.run_scenario("catalog")


def test_launcher_serves_health_without_login_or_mcp(tmp_path):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    process = subprocess.Popen(
        [sys.executable, "-m", "yemen_customer_service.public_demo.launch"],
        cwd=tmp_path,
        env={**os.environ, **ENV, "PORT": str(port)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/_stcore/health", timeout=1
                ) as response:
                    assert response.status == 200
                    assert response.read() == b"ok"
                break
            except (urllib.error.URLError, TimeoutError):
                assert process.poll() is None, process.communicate()
                assert time.monotonic() < deadline
                time.sleep(0.1)
        # No filesystem database is opened by startup or a health request.
        assert not list(tmp_path.rglob("*.sqlite3"))
    finally:
        process.terminate()
        process.communicate(timeout=15)


def test_launcher_refuses_without_flag_and_does_not_echo_credentials():
    result = subprocess.run(
        [sys.executable, "-m", "yemen_customer_service.public_demo.launch"],
        env={**os.environ, **ENV, "PUBLIC_DEMO": "false", "OPENAI_API_KEY": "DO-NOT-ECHO"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode != 0
    assert "PUBLIC_DEMO_STARTUP_REFUSED" in result.stderr
    assert "DO-NOT-ECHO" not in result.stdout + result.stderr


def test_deployment_contract_and_source_isolation():
    root = APP.parents[3]
    dockerfile = (root / "deployment/public-demo.Dockerfile").read_text()
    blueprint = (root / "deployment/render-public-demo.yaml").read_text()
    assert "USER 10001:10001" in dockerfile
    assert "yemen_customer_service.public_demo.launch" in dockerfile
    assert "plan: free" in blueprint
    assert 'autoDeployTrigger: "off"' in blueprint
    assert "healthCheckPath: /_stcore/health" in blueprint
    assert "disk:" not in blueprint
    assert "fromGroup:" not in blueprint
    for source in APP.parent.glob("*.py"):
        content = source.read_text(encoding="utf-8")
        assert "from yemen_customer_service.agent" not in content
        assert "from yemen_customer_service.hosting" not in content
