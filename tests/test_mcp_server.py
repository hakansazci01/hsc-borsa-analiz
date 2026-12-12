"""MCP SUNUCUSU (salt okunur araçlar) — stdio mantığı + HTTP köprüsü.

Ağ YOK, emir YOK; araçlar yalnızca durum/verdict/sağlık okur.
"""
from __future__ import annotations

from ui import mcp_server as mcp


def test_initialize_ve_tools_list():
    r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert r["result"]["protocolVersion"]
    assert r["result"]["capabilities"] == {"tools": {}}
    tools = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    adlar = {t["name"] for t in tools["result"]["tools"]}
    assert adlar == {"system_status", "edge_verdict", "health"}


def test_tools_call_ve_bilinmeyen():
    r = mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "system_status", "arguments": {}}})
    assert r["result"]["content"][0]["type"] == "text"
    bilinmeyen = mcp.handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                             "params": {"name": "yok", "arguments": {}}})
    assert bilinmeyen["result"]["isError"] is True
    hata = mcp.handle({"jsonrpc": "2.0", "id": 5, "method": "yok"})
    assert hata["error"]["code"] == -32601


def test_bildirim_yanit_uretmez():
    assert mcp.handle({"jsonrpc": "2.0",
                       "method": "notifications/initialized"}) is None


def test_http_kopru():
    from fastapi.testclient import TestClient

    from backend.app.main import app

    with TestClient(app) as c:
        r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert r.status_code == 200
        assert len(r.json()["result"]["tools"]) == 3
        n = c.post("/mcp", json={"jsonrpc": "2.0",
                                "method": "notifications/initialized"})
        assert n.status_code == 202
