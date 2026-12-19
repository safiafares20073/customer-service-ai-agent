"""Durable Supabase reservations. No local counter, initialization or fallback."""

import json
import os
import re
from uuid import uuid4

import httpx

from yemen_customer_service.public_demo.settings import paid_allowed, supabase_configuration


class DemoLimit(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class RequestLedger:
    def __init__(self, *, transport: httpx.BaseTransport | None = None):
        # Dependency injection for offline tests only; no browser/model setting.
        self._transport = transport

    def reserve(self, session_id):
        if not paid_allowed():
            raise DemoLimit("disabled")
        if not isinstance(session_id, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{32,128}", session_id
        ):
            raise DemoLimit("ledger")
        url, key, ledger_id = supabase_configuration(os.environ)
        request_id = str(uuid4())
        payload = {
            "p_ledger_id": ledger_id,
            "p_session_id": session_id,
            "p_request_id": request_id,
            "p_daily_limit": int(os.getenv("PUBLIC_DEMO_DAILY_REQUESTS", "100")),
            "p_session_limit": int(os.getenv("PUBLIC_DEMO_SESSION_REQUESTS", "20")),
        }
        try:
            with httpx.Client(
                timeout=5,
                trust_env=False,
                follow_redirects=False,
                transport=self._transport or httpx.HTTPTransport(retries=0),
            ) as client:
                response = client.post(
                    url + "/rest/v1/rpc/reserve_demo_request",
                    headers={"apikey": key, "Accept": "application/json"},
                    json=payload,
                )
            # Paused projects, bad grants, missing rows/schema, timeouts, redirects
            # and ambiguous responses ALL block OpenAI. Never retry/refund/reset.
            if response.status_code != 200 or len(response.content) > 2048:
                raise DemoLimit("ledger")
            body = json.loads(response.content)
            if (
                not isinstance(body, dict)
                or set(body) != {"version", "ledger_id", "request_id", "outcome"}
                or type(body["version"]) is not int
                or body["version"] != 1
                or body["ledger_id"] != ledger_id
                or body["request_id"] != request_id
                or body["outcome"] not in {"reserved", "daily", "session"}
            ):
                raise DemoLimit("ledger")
            if body["outcome"] != "reserved":
                raise DemoLimit(body["outcome"])
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            raise DemoLimit("ledger") from None
        # Approval may have expired while waiting for storage. Count the reserved
        # attempt, but don't allow a subsequent paid request in that case.
        if not paid_allowed():
            raise DemoLimit("disabled")
