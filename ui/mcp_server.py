"""MCP SERVER — read-only araçlar sunan minimal stdio JSON-RPC sunucusu (P1).

Model Context Protocol (MCP) stdio transport'u ile çalışan hafif bir sunucu.
Yalnızca OKUMA araçları sunar: sistem durumu, edge verdict, sağlık. Emir yok.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, go=False sabit.
Çalıştırma: python -m ui.mcp_server  (stdio)
"""

from __future__ import annotations

import json
import sys
from typing import Any

TOOLS = [
    {"name": "system_status", "description": "Sistem durumu ve edge verdict özeti.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "edge_verdict", "description": "Edge verdict dosyasını doğrula ve döndür.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "health", "description": "Koruma sürücüsü son tur raporu.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def _tool_result(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "system_status":
        try:
            from ui import order_gate
            v = order_gate.read_edge_verdict() if hasattr(order_gate, "read_edge_verdict") else {}
        except Exception:
            v = {}
        return {"content": [{"type": "text", "text": json.dumps(
            {"go": v.get("go"), "paper_go": v.get("paper_go"),
             "verdict": v.get("verdict"), "live_allowed": False},
            ensure_ascii=False)}]}
    if name == "edge_verdict":
        try:
            from ui import edge_sign
            ok, reason = edge_sign.dogrula_dosya()
        except Exception as exc:
            ok, reason = False, str(exc)
        return {"content": [{"type": "text", "text": json.dumps(
            {"valid": ok, "reason": reason, "live_allowed": False},
            ensure_ascii=False)}]}
    if name == "health":
        try:
            from backend.app.services import koruma_surucusu as ks
            d = ks.durum()
        except Exception as exc:
            d = {"ok": False, "reason_code": str(exc)}
        return {"content": [{"type": "text", "text": json.dumps(d, ensure_ascii=False)[:4000]}]}
    return {"content": [{"type": "text", "text": f"bilinmeyen arac: {name}"}],
            "isError": True}


def handle(msg: dict[str, Any]) -> dict[str, Any] | None:
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "hsc-borsa-mcp", "version": "0.1.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        res = _tool_result(name, args)
        return {"jsonrpc": "2.0", "id": mid, "result": res}
    if method == "notifications/initialized":
        return None
    # unknown
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found"}}
    return None


def main() -> int:
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle(msg)
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
