import asyncio
import json
import os
import sys

import pytest

from backedby import Checker

pytest.importorskip("mcp")


def call(server, **arguments):
    result = asyncio.run(server.call_tool("check_text", arguments))
    if isinstance(result, tuple):                         # mcp 1.x: (content, structured content)
        result = result[0]
    return json.loads(getattr(result, "content", result)[0].text)


def test_check_text(tmp_path, judge):
    from backedby.mcp_server import build
    note = tmp_path / "heap.md"
    note.write_text("A heap is a tree with the smallest key on top.", encoding="utf-8")
    claim = "A heap is a kind of tree."
    server = build([str(tmp_path)], checker=Checker(judge=judge({("A heap is a tree", claim): (0.98, 0.0)})))
    report = call(server, text=f"{claim} The heap was built in Paris.")
    assert [s["verdict"] for s in report["sentences"]] == ["supported", "unsupported"]
    assert report["sentences"][1]["quotes"] == []
    assert call(server, text=claim, evidence="Bananas are yellow.")["summary"]["supported"] == 0


def test_the_real_server_over_stdio(tmp_path):
    """Starts ``backedby mcp`` as a client would and asks for its tools. No model is loaded."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    (tmp_path / "heap.md").write_text("A heap is a tree.", encoding="utf-8")

    async def tools():
        command = StdioServerParameters(command=sys.executable, args=["-m", "backedby", "mcp", str(tmp_path)],
                                        env={**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)})
        async with stdio_client(command) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            return [t.name for t in (await session.list_tools()).tools]

    assert asyncio.run(asyncio.wait_for(tools(), 60)) == ["check_text"]
