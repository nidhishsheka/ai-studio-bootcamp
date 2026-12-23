"""Talk to the server through a real MCP client (in memory, no subprocess)."""

import json

import anyio
import pytest
from mcp.client.client import Client
from mcp.types import ElicitResult

import agent.tools as tools
from mcp_server.server import server


@pytest.fixture(autouse=True)
def temp_ticket_store(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "NEW_TICKETS", tmp_path / "created.json")


def run(coro_fn):
    return anyio.run(coro_fn)


def payload(result):
    return result.structured_content if result.structured_content is not None else json.loads(result.content[0].text)


def test_lists_tools_and_resources():
    async def go():
        async with Client(server) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            uris = {str(r.uri) for r in (await c.list_resources()).resources}
            return names, uris
    names, uris = run(go)
    assert names == {"search_manuals", "create_service_ticket"}
    assert uris == {"manuals://list", "tickets://open"}


def test_search_manuals_returns_citable_excerpts():
    async def go():
        async with Client(server) as c:
            return await c.call_tool("search_manuals", {"query": "AV-PMK-300 kit", "k": 2})
    res = payload(run(go))
    hits = res["result"] if isinstance(res, dict) and "result" in res else res
    assert hits[0]["manual"] == "aerovent_v300_ventilator.pdf" and "page" in hits[0] and len(hits) == 2


ARGS = {"hospital": "Lakeside General", "equipment": "Infusion Pump", "issue": "Door latch broken", "priority": "high"}


@pytest.mark.parametrize("mode", ["auto", "legacy"])  # newest protocol and the older session-based one
@pytest.mark.parametrize("action, confirm, created", [("accept", True, True), ("accept", False, False),
                                                     ("decline", None, False)])
def test_ticket_creation_asks_the_user(action, confirm, created, mode):
    asked = []

    async def on_elicit(context, params):
        asked.append(params.message)
        return ElicitResult(action=action, content={"confirm": confirm} if confirm is not None else None)

    async def go():
        async with Client(server, elicitation_callback=on_elicit, mode=mode) as c:
            return await c.call_tool("create_service_ticket", ARGS)
    res = payload(run(go))
    assert asked and "HIGH ticket for Infusion Pump at Lakeside General" in asked[0]
    assert res["created"] is created
    assert tools.NEW_TICKETS.exists() is created


def test_open_tickets_resource():
    async def go():
        async with Client(server) as c:
            return await c.read_resource("tickets://open")
    data = json.loads(run(go).contents[0].text)
    assert {"TKT-0002", "TKT-0003"} <= {t["ticket_id"] for t in data}
    assert all(t["status"] in ("open", "in_progress") for t in data)


def test_client_that_cannot_ask_a_human_creates_nothing():
    async def go():
        async with Client(server) as c:  # no elicitation_callback: this host can't show a confirm prompt
            return await c.call_tool("create_service_ticket", ARGS)
    # The server refuses with a protocol error naming the missing capability; nothing is created.
    with pytest.raises(BaseException) as exc:
        run(go)

    def messages(e):  # the error arrives wrapped in exception groups from the async task group
        return [str(e)] + [m for sub in getattr(e, "exceptions", []) for m in messages(sub)]
    assert any("elicitation capability" in m for m in messages(exc.value))
    assert not tools.NEW_TICKETS.exists()
