"""Seven real MCP tools, backed exclusively by fresh in-memory sample data.

This deliberately separate tool surface cannot open a configured database, send
email, contact a helpdesk or accept customer-supplied ticket contents. All orders
here are PUBLIC synthetic props, not authenticated customer accounts.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from typing import Literal

from jsonschema import Draft202012Validator
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from yemen_customer_service.public_demo.settings import validate_environment
from yemen_customer_service.storage.database import MIGRATIONS, Database
from yemen_customer_service.storage.store import Store
from yemen_customer_service.tool_server.models import Identifier, Limit, Query, Topic

SAMPLE_SUBJECT = "DEMO: Example Headphones delivery question"
SAMPLE_MESSAGE = "Synthetic sample only: please explain the example shipping policy."
SAMPLE_TICKET_ID = "DEMO-TICKET-001"


def tool_result(payload: dict, *, error=False) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(payload))],
        structuredContent=payload,
        isError=error,
    )


class PublicDemoMCP(FastMCP):
    async def list_tools(self):
        tools = await super().list_tools()
        for tool in tools:
            tool.inputSchema["additionalProperties"] = False
        return tools

    async def call_tool(self, name, arguments):
        try:
            definitions = {tool.name: tool.inputSchema for tool in await self.list_tools()}
            if name not in definitions or not Draft202012Validator(definitions[name]).is_valid(
                arguments
            ):
                return tool_result({"error": "INVALID_DEMO_INPUT"}, error=True)
            return await super().call_tool(name, arguments)
        except Exception:
            # Never echo invalid arguments or detailed framework/storage errors.
            return tool_result({"error": "DEMO_UNAVAILABLE"}, error=True)


class SampleDatabase:
    """Only :memory: is possible; no path argument or filesystem initialization."""

    def __init__(self):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA temp_store=MEMORY")
        self._conn.execute("PRAGMA max_page_count=128")
        with self.connect(write=True) as conn:
            for statements in MIGRATIONS.values():
                for statement in statements:
                    conn.execute(statement)
            Database.seed_catalog(conn)  # Never calls development identity/order seeding.
            conn.execute("INSERT INTO customers VALUES ('public-sample', 'Synthetic sample')")
            conn.execute("INSERT INTO orders VALUES ('DEMO-100', 'public-sample', 'shipped', NULL)")
            conn.execute(
                "CREATE TABLE simulated_tickets (ticket_id TEXT PRIMARY KEY, status TEXT NOT NULL)"
            )

    @contextmanager
    def connect(self, *, write=False):
        # FastMCP executes synchronous tools in worker threads. Serialize access to
        # the one memory-only connection; each subprocess owns its own database.
        with self._lock:
            try:
                if write:
                    self._conn.execute("BEGIN IMMEDIATE")
                yield self._conn
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise

    def close(self):
        self._conn.close()


def build_server(database: SampleDatabase) -> FastMCP:
    server = PublicDemoMCP("Public synthetic customer service demo", log_level="ERROR")
    catalog = Store(database)
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    simulated_write = ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False
    )

    @server.tool(annotations=read)
    def list_products(limit: Limit = 10) -> CallToolResult:
        """List synthetic sample products only."""
        return tool_result(catalog.list_products(limit=limit))

    @server.tool(annotations=read)
    def search_products(query: Query, limit: Limit = 10) -> CallToolResult:
        """Search only the synthetic in-memory catalog."""
        return tool_result(catalog.search_products(query=query, limit=limit))

    @server.tool(annotations=read)
    def get_product_details(product_id: Literal["P-100", "P-200", "P-300"]) -> CallToolResult:
        """Read an example product's synthetic price and stock."""
        return tool_result(catalog.get_product_details(product_id))

    @server.tool(annotations=read)
    def get_store_policies(topic: Topic) -> CallToolResult:
        """Read example policies, not a real store's commitments."""
        return tool_result(catalog.get_store_policies(topic))

    @server.tool(annotations=read)
    def verify_order_access(order_id: Identifier) -> CallToolResult:
        """Simulate an order check. No identity is verified; only DEMO-100 exists."""
        return tool_result(
            {
                "simulated": True,
                "authorized": order_id == "DEMO-100",
                "scope": "public synthetic sample only; not customer authentication",
            }
        )

    @server.tool(annotations=read)
    def get_order_status(order_id: Identifier) -> CallToolResult:
        """Read the public synthetic prop DEMO-100; deny every other ID."""
        with database.connect() as conn:
            row = conn.execute(
                "SELECT order_id, status, estimated_delivery FROM orders WHERE order_id=?",
                (order_id,),
            ).fetchone()
        if row is None:
            return tool_result({"simulated": True, "error": "DEMO_ORDER_ONLY"})
        return tool_result({"simulated": True, **dict(row)})

    @server.tool(annotations=simulated_write)
    def create_support_ticket(
        sample_issue: Literal["DEMO-ISSUE-1"], confirmed: bool = False
    ) -> CallToolResult:
        """SIMULATE a fixed sample ticket only after the UI's explicit confirmation.

        There is no external helpdesk, email, editable personal data or real ticket.
        Replays return the same disposable simulated ID within this process.
        """
        if confirmed is not True:
            return tool_result({"simulated": True, "error": "CONFIRMATION_REQUIRED"})
        with database.connect(write=True) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO simulated_tickets VALUES (?, 'simulated')",
                (SAMPLE_TICKET_ID,),
            )
        return tool_result(
            {
                "simulated": True,
                "ticket_id": SAMPLE_TICKET_ID,
                "status": "simulated",
                "notice": "No real ticket created. No email sent. "
                "Discarded when this MCP process exits.",
            }
        )

    return server


def main():
    validate_environment()
    database = SampleDatabase()
    try:
        build_server(database).run(transport="stdio")
    finally:
        database.close()


if __name__ == "__main__":
    main()
