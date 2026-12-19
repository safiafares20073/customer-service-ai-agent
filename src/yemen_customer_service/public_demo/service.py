"""Finite scripted scenarios over genuine MCP stdio, with no LLM or HTTP client."""

import asyncio
import json
import sys
import threading
import time
from dataclasses import dataclass, field

import anyio
from mcp import StdioServerParameters

from yemen_customer_service.public_demo.settings import validate_environment
from yemen_customer_service.tool_server.client import protocol_session

SCENARIOS = {
    "catalog": (("list_products", {}),),
    "search": (("search_products", {"query": "Headphones"}),),
    "stock": (("get_product_details", {"product_id": "P-300"}),),
    "policies": (("get_store_policies", {"topic": "all"}),),
    "order": (
        ("verify_order_access", {"order_id": "DEMO-100"}),
        ("get_order_status", {"order_id": "DEMO-100"}),
    ),
    "denied": (
        ("verify_order_access", {"order_id": "NOT-A-DEMO-ORDER"}),
        ("get_order_status", {"order_id": "NOT-A-DEMO-ORDER"}),
    ),
    "ticket": (("create_support_ticket", {"sample_issue": "DEMO-ISSUE-1", "confirmed": True}),),
}
EXPECTED_TOOLS = {name for calls in SCENARIOS.values() for name, _ in calls}
MAX_ACTIONS = 20
MAX_HISTORY = 12
ACTION_TIMEOUT = 30


class DemoUnavailable(Exception):
    """Safe, content-free public failure."""


class Capacity:
    """One active MCP process, at most 60 starts/hour across ALL browser sessions.

    This is a single-worker demo, not a distributed anti-abuse or billing control.
    Fixed-size counters reset on process restart; paid execution is impossible.
    """

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._active = False
        self._window = clock()
        self._starts = 0

    def acquire(self):
        with self._lock:
            now = self._clock()
            if now - self._window >= 3600:
                self._window, self._starts = now, 0
            if self._active or self._starts >= 60:
                raise DemoUnavailable
            self._active = True
            self._starts += 1

    def release(self):
        with self._lock:
            self._active = False


@dataclass
class DemoSession:
    actions: int = 0
    last_action: float = float("-inf")
    pending_ticket: bool = False
    ticket_done: bool = False
    history: list[dict] = field(default_factory=list)

    def reserve(self, now: float):
        if self.actions >= MAX_ACTIONS or now - self.last_action < 1:
            raise DemoUnavailable
        self.actions += 1
        self.last_action = now


async def run_scenario(scenario: str) -> list[dict]:
    validate_environment()
    if scenario not in SCENARIOS:
        raise DemoUnavailable
    # Pass only this mode, never host credentials/storage or development identity.
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "yemen_customer_service.public_demo.server"],
        env={"PUBLIC_DEMO": "true", "APP_ENV": "public-demo", "PUBLIC_DEMO_MODE": "scripted"},
    )
    results = []
    with anyio.fail_after(ACTION_TIMEOUT):
        # The existing SDK adapter keeps MCP shutdown safe after tool timeouts.
        async with protocol_session(params) as session:
            available = {tool.name for tool in (await session.list_tools()).tools}
            if available != EXPECTED_TOOLS:
                raise DemoUnavailable
            for name, arguments in SCENARIOS[scenario]:
                result = await session.call_tool(name, arguments)
                body = result.structuredContent
                if result.isError or not isinstance(body, dict) or len(json.dumps(body)) > 12000:
                    raise DemoUnavailable
                results.append({"tool": name, "result": body})
    return results


def perform(state: DemoSession, scenario: str, capacity: Capacity) -> list[dict]:
    validate_environment()
    if scenario not in SCENARIOS or (
        scenario == "ticket" and (not state.pending_ticket or state.ticket_done)
    ):
        raise DemoUnavailable
    state.reserve(time.monotonic())
    capacity.acquire()
    try:
        results = asyncio.run(run_scenario(scenario))
    finally:
        capacity.release()
    if scenario == "ticket":
        state.pending_ticket = False
        state.ticket_done = True
    state.history = [*state.history, {"scenario": scenario, "calls": results}][-MAX_HISTORY:]
    return results
