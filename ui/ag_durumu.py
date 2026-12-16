"""B.2 — Ağ durumu: dinlenen portlar/adresler, 0.0.0.0 uyarısı, ölçülemedi.
Salt okunur (psutil.net_connections); bağlantı açmaz, veri göndermez."""
from __future__ import annotations

from typing import Any, Callable

VARSAYILAN_ACIK_ADRESLER = ("0.0.0.0", "::", "")


def _sadelestir(conn: Any) -> dict[str, Any] | None:
    try:
        laddr = getattr(conn, "laddr", None)
        if laddr is None and isinstance(conn, dict):
            laddr = conn.get("laddr")
        if laddr is None:
            return None
        ip = getattr(laddr, "ip", None)
        port = getattr(laddr, "port", None)
        if ip is None and isinstance(laddr, dict):
            ip, port = laddr.get("ip"), laddr.get("port")
        if ip is None or port is None:
            return None
        pid = getattr(conn, "pid", None)
        if pid is None and isinstance(conn, dict):
            pid = conn.get("pid")
        return {"adres": str(ip), "port": int(port), "pid": pid}
    except (TypeError, ValueError):
        return None


def dinlenenler(fetch_fn: Callable[[], Any] | None = None) -> dict[str, Any]:
    """Dinlenen soketleri listele. Kaynak okunamazsa ``olculemedi=True``."""
    if fetch_fn is None:
        def fetch_fn() -> Any:
            import psutil
            return [c for c in psutil.net_connections(kind="inet")
                    if str(getattr(c, "status", "")) == "LISTEN"]
    try:
        ham = fetch_fn() or []
    except Exception as exc:  # noqa: BLE001
        return {"olculemedi": True, "dinlenenler": [], "acik_adresler": [],
                "mesaj": f"Ağ durumu ölçülemedi ({type(exc).__name__})."}
    kayitlar: list[dict[str, Any]] = []
    for c in ham:
        d = _sadelestir(c)
        if d is not None and d not in kayitlar:
            kayitlar.append(d)
    kayitlar.sort(key=lambda x: (x["port"], x["adres"]))
    acik = [d for d in kayitlar if d["adres"] in VARSAYILAN_ACIK_ADRESLER]
    uyari = ("" if not acik else
             f"{len(acik)} soket tüm arayüzlere açık (0.0.0.0 / ::) — "
             "yalnız gerekliyse 127.0.0.1'e bağlayın.")
    return {"olculemedi": False, "dinlenenler": kayitlar,
            "acik_adresler": acik, "uyari": uyari,
            "mesaj": uyari}
