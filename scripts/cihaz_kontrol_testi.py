"""Mobil <-> PC kontrol yolu (canlı backend, gerçek WS)."""
import json
import os
import time
import uuid

from websocket import create_connection

URL = "ws://127.0.0.1:8010/ws/seq?device={}"
ODAK = os.environ.get("HSC_TEST_TARGET", "varliklarim")


def baglan(device):
    ws = create_connection(URL.format(device), timeout=8)
    ws.settimeout(1)
    try:
        while True:
            ws.recv()  # catch-up kuyruğunu boşalt
    except Exception:
        pass
    ws.settimeout(8)
    return ws


def gonder(ws, action, target):
    ws.send(json.dumps({
        "type": "command", "seq": 1, "action": action, "target": target,
        "client_order_id": uuid.uuid4().hex, "ts": time.time(),
    }))


def bekle(ws, anahtar, sure=6):
    son = time.time() + sure
    while time.time() < son:
        try:
            m = ws.recv()
        except Exception:
            return None
        if anahtar in m:
            return m
    return None


pc = baglan("masaustu")
mob = baglan("mobil")

gonder(pc, "focus_page", ODAK)
m1 = bekle(mob, "focus_page")
print("PC -> MOBIL focus_page:", "OK" if m1 else "BASARISIZ")
print("   alinan:", (m1 or "")[:140])

gonder(mob, "navigate", "cihaz_aynasi")
m2 = bekle(pc, "navigate")
print("MOBIL -> PC navigate:", "OK" if m2 else "BASARISIZ")
print("   alinan:", (m2 or "")[:140])

gonder(pc, "place_order", "BTC_TRY")
ack = bekle(pc, "eylem_yasak", 4) or bekle(pc, "ack", 2)
print("yasak eylem reddi:", "OK" if ack and "eylem_yasak" in ack else "BASARISIZ")
print("   alinan:", (ack or "")[:140])
m3 = bekle(mob, "place_order", 2)
print("yasak eylem yayinlandi mi (hayir olmali):", "EVET-HATA" if m3 else "hayir")

pc.close()
mob.close()
