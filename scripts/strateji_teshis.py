"""P0-56 — olasılık motoru strateji teşhisi (SALT OKUMA).

Ledger'daki AL/SAT kayıtlarını okur, sembol bazında FIFO eşleştirir ve
ölçülebilen her şeyi sayıyla raporlar. Hiçbir dosyayı yazmaz/değiştirmez.

Eksik alanlar (ör. mfe_pct/mae_pct, probability) uydurulmaz; "veri yok"
olarak raporlanır.

Kullanım:
    python scripts/strateji_teshis.py
    python scripts/strateji_teshis.py --ledger users/olasilik_motor_ledger.jsonl \
        --state users/olasilik_motor_state.json --json
"""
from __future__ import annotations

import argparse
import collections
import datetime as _dt
import json
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
DEFAULT_STATE = ROOT / "users" / "olasilik_motor_state.json"

FEATURE_FIELDS = ("atr_pct", "rsi", "edge_turu", "beklenen_net_pct", "rejim", "spread_pct")
KAPANIS_ALANLARI = ("price", "entry_price", "bars_held", "mfe_ts", "mfe_bars", "mae_ts", "mae_bars")


def _num(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


def _r(value: float | None, nd: int = 4) -> float | None:
    return None if value is None else round(float(value), nd)


def load_ledger(path: str | Path) -> tuple[list[tuple[int, dict[str, Any]]], int, bool]:
    """Ledger satırlarını (satır_no, kayıt) olarak döndür; dosya yoksa boş."""
    p = Path(path)
    records: list[tuple[int, dict[str, Any]]] = []
    invalid = 0
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return records, invalid, False
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, json.JSONDecodeError):
            invalid += 1
            continue
        if not isinstance(row, dict):
            invalid += 1
            continue
        records.append((lineno, row))
    return records, invalid, True


def _sorted_records(records: list[tuple[int, dict[str, Any]]]) -> list[tuple[int, dict[str, Any]]]:
    return sorted(records, key=lambda item: (_num(item[1].get("ts")) or 0.0, item[0]))


def pair_trades(records: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    """Aynı sembolde zaman sıralı FIFO AL→SAT eşleştirmesi."""
    queues: dict[str, collections.deque[tuple[int, dict[str, Any]]]] = collections.defaultdict(collections.deque)
    pairs: list[dict[str, Any]] = []
    unmatched_closes: list[tuple[int, dict[str, Any]]] = []
    for lineno, row in _sorted_records(records):
        side = row.get("side")
        sym = str(row.get("symbol") or "")
        if side == "AL":
            queues[sym].append((lineno, row))
        elif side == "SAT":
            if queues[sym]:
                open_ln, open_row = queues[sym].popleft()
                pairs.append({
                    "symbol": sym,
                    "open": open_row,
                    "close": row,
                    "open_line": open_ln,
                    "close_line": lineno,
                    "duration_sec": max(0.0, (_num(row.get("ts")) or 0.0) - (_num(open_row.get("ts")) or 0.0)),
                })
            else:
                unmatched_closes.append((lineno, row))
    unmatched_opens: list[tuple[int, dict[str, Any]]] = []
    for sym in sorted(queues):
        for item in queues[sym]:
            unmatched_opens.append(item)
    unmatched_opens.sort(key=lambda x: x[0])
    return {
        "pairs": pairs,
        "unmatched_closes": unmatched_closes,
        "unmatched_opens": unmatched_opens,
        "unmatched_open_by_symbol": dict(collections.Counter(
            str(r.get("symbol") or "") for _, r in unmatched_opens)),
    }


def field_inventory(records: list[tuple[int, dict[str, Any]]]) -> dict[str, Any]:
    sides: dict[str, list[dict[str, Any]]] = {"AL": [], "SAT": []}
    other = 0
    for _, row in records:
        side = row.get("side")
        if side in sides:
            sides[side].append(row)
        else:
            other += 1
    all_fields = sorted({k for _, row in records for k in row})
    inv: dict[str, Any] = {}
    for field in all_fields:
        inv[field] = {}
        for side in ("AL", "SAT"):
            rows = sides[side]
            filled = sum(1 for r in rows if r.get(field) is not None)
            inv[field][side] = {"dolu": filled, "toplam": len(rows), "bos": len(rows) - filled}
    return {
        "kayit": {"toplam": len(records), "AL": len(sides["AL"]), "SAT": len(sides["SAT"]), "diger": other},
        "alanlar": inv,
    }


def _hour_local(ts: Any) -> int | None:
    f = _num(ts)
    if f is None:
        return None
    # Türkiye saati UTC+3; ledger ts epoch saniye.
    return _dt.datetime.fromtimestamp(f + 3 * 3600, tz=_dt.timezone.utc).hour


def _boot_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    nets = [_num(r.get("net_pct")) or 0.0 for r in rows]
    gross = [_num(r.get("gross_pct")) or 0.0 for r in rows]
    costs = [_num(r.get("cost_pct")) or 0.0 for r in rows]
    n = len(rows)
    return {
        "n": n,
        "net_toplam": _r(sum(nets), 6),
        "net_ort": _r(sum(nets) / n if n else None, 6),
        "gross_toplam": _r(sum(gross), 6),
        "gross_ort": _r(sum(gross) / n if n else None, 6),
        "cost_toplam": _r(sum(costs), 6),
        "kazanan_net_pozitif": sum(1 for x in nets if x > 0),
        "kaybeden_net_negatif": sum(1 for x in nets if x < 0),
        "net_sifir": sum(1 for x in nets if x == 0),
        "gross_pozitif": sum(1 for x in gross if x > 0),
    }


def analyze(ledger_path: str | Path = DEFAULT_LEDGER,
            state_path: str | Path | None = DEFAULT_STATE) -> dict[str, Any]:
    records, invalid, exists = load_ledger(ledger_path)
    closes = [r for _, r in records if r.get("side") == "SAT"]
    opens = [r for _, r in records if r.get("side") == "AL"]
    pairing = pair_trades(records)
    pairs = pairing["pairs"]
    paired_closes = [p["close"] for p in pairs]

    out: dict[str, Any] = {
        "kaynak": {
            "ledger": str(ledger_path),
            "state": str(state_path) if state_path else None,
            "ledger_var": exists,
            "bozuk_satir": invalid,
            "veri_yok": not exists or not records,
        },
        "envanter": field_inventory(records),
        "eslestirme": {
            "eslesen": len(pairs),
            "eslesmeyen_SAT": len(pairing["unmatched_closes"]),
            "acik_AL": len(pairing["unmatched_opens"]),
            "acik_AL_sembol": pairing["unmatched_open_by_symbol"],
        },
    }

    if not exists or not records:
        out["veri_yok"] = "ledger bulunamadı veya boş"
        return out

    # --- Toplamlar (tüm SAT satırları)
    out["toplam"] = _boot_stats(closes)
    out["toplam"]["acik_AL_kayit"] = len(opens) - len(pairs)

    # --- Reason grupları
    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for close in closes:
        groups[str(close.get("reason") or "bilinmiyor")].append(close)
    group_out = []
    for reason, rows in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        st = _boot_stats(rows)
        st["reason"] = reason
        st["mfe_dolu"] = sum(1 for r in rows if _num(r.get("mfe_pct")) is not None)
        st["mfe_pozitif"] = sum(1 for r in rows if (_num(r.get("mfe_pct")) or 0.0) > 0)
        group_out.append(st)
    out["gruplar"] = group_out

    # --- MFE / MAE (yalnız dolu alanlar; eksikte tahmin yok)
    mfe_rows = [({"close": c}, _num(c.get("mfe_pct"))) for c in closes]
    mfe_filled = [(p, v) for p, v in mfe_rows if v is not None]
    mfe_missing = [p for p, v in mfe_rows if v is None]
    mfe_vals = [v for _, v in mfe_filled if v is not None]
    pos_mfe_neg_net = [
        p for p, v in mfe_filled
        if v > 0 and (_num(p["close"].get("net_pct")) or 0.0) < 0
    ]
    pos_mfe_net_nonpos = [
        p for p, v in mfe_filled
        if v > 0 and (_num(p["close"].get("net_pct")) or 0.0) <= 0
    ]
    pos_mfe_gross_nonpos = [
        p for p, v in mfe_filled
        if v > 0 and (_num(p["close"].get("gross_pct")) or 0.0) <= 0
    ]
    pos_mfe_over_cost_neg = [
        p for p, v in mfe_filled
        if v > (_num(p["close"].get("cost_pct")) or 0.0)
        and (_num(p["close"].get("net_pct")) or 0.0) < 0
    ]
    out["mfe"] = {
        "kapanis_toplam": len(closes),
        "mfe_dolu": len(mfe_filled),
        "mfe_eksik": len(mfe_missing),
        "mfe_pozitif": sum(1 for v in mfe_vals if v > 0),
        "mfe_sifir": sum(1 for v in mfe_vals if v == 0),
        "mfe_negatif": sum(1 for v in mfe_vals if v < 0),
        "mfe_ort": _r(sum(mfe_vals) / len(mfe_vals) if mfe_vals else None, 4),
        "mfe_medyan": _r(statistics.median(mfe_vals) if mfe_vals else None, 4),
        "mfe_gt_0_net_negatif": len(pos_mfe_neg_net),
        "mfe_gt_0_net_nonpozitif": len(pos_mfe_net_nonpos),
        "mfe_gt_0_gross_nonpozitif": len(pos_mfe_gross_nonpos),
        "mfe_gt_cost_net_negatif": len(pos_mfe_over_cost_neg),
        "mfe_dolu_donem": (
            "veri var" if mfe_filled else "veri yok"
        ),
        "mfe_suresi": "veri yok: ledger mfe_pct değerini tutuyor, zirve zamanı/bar indeksi alanı yok",
        "not": "MFE süresi (mum sayısı) ledger'da ölçülemez; yalnız mfe_pct vardır.",
    }
    out["mfe"]["mfe_dolu_ozet"] = _boot_stats([p["close"] for p, _ in mfe_filled])
    out["mfe"]["mfe_yok_ozet"] = _boot_stats([p["close"] for p in mfe_missing])

    # --- İzleyen stop: MFE zirvesi - çıkış (gross) farkı
    trail_pairs = [p for p in pairs if str(p["close"].get("reason") or "") == "izleyen_stop"]
    trail_mfe = [(p, _num(p["close"].get("mfe_pct"))) for p in trail_pairs]
    trail_mfe = [(p, v) for p, v in trail_mfe if v is not None]
    gaps = []
    for p, mfe_v in trail_mfe:
        gross = _num(p["close"].get("gross_pct")) or 0.0
        gaps.append(float(mfe_v) - gross)
    out["izleyen_stop"] = {
        "n": len(trail_pairs),
        "net_toplam": _r(sum(_num(p["close"].get("net_pct")) or 0.0 for p in trail_pairs), 6),
        "gross_toplam": _r(sum(_num(p["close"].get("gross_pct")) or 0.0 for p in trail_pairs), 6),
        "cost_toplam": _r(sum(_num(p["close"].get("cost_pct")) or 0.0 for p in trail_pairs), 6),
        "kazanan": sum(1 for p in trail_pairs if (_num(p["close"].get("net_pct")) or 0.0) > 0),
        "kaybeden": sum(1 for p in trail_pairs if (_num(p["close"].get("net_pct")) or 0.0) < 0),
        "mfe_dolu": len(trail_mfe),
        "mfe_pozitif": sum(1 for _, v in trail_mfe if (v or 0.0) > 0),
        "mfe_eksi_cikis_ort": _r(sum(gaps) / len(gaps) if gaps else None, 4),
        "mfe_eksi_cikis_medyan": _r(statistics.median(gaps) if gaps else None, 4),
        "mfe_eksi_cikis_min": _r(min(gaps) if gaps else None, 4),
        "mfe_eksi_cikis_max": _r(max(gaps) if gaps else None, 4),
    }

    # --- Maliyet dağılımı
    gross_pos = [c for c in closes if (_num(c.get("gross_pct")) or 0.0) > 0]
    within_cost = [
        c for c in gross_pos
        if (_num(c.get("gross_pct")) or 0.0) <= (_num(c.get("cost_pct")) or 0.0)
    ]
    over_cost = [
        c for c in gross_pos
        if (_num(c.get("gross_pct")) or 0.0) > (_num(c.get("cost_pct")) or 0.0)
    ]
    net_pos = [c for c in closes if (_num(c.get("net_pct")) or 0.0) > 0]
    net_nonpos = [c for c in closes if (_num(c.get("net_pct")) or 0.0) <= 0]
    cost_vals = collections.Counter(
        round(_num(c.get("cost_pct")) or 0.0, 6) for c in closes
    )
    out["maliyet"] = {
        "cost_toplam": _r(sum(_num(c.get("cost_pct")) or 0.0 for c in closes), 4),
        "cost_ortalama": _r(sum(_num(c.get("cost_pct")) or 0.0 for c in closes) / len(closes) if closes else None, 4),
        "cost_degerleri": {str(k): v for k, v in sorted(cost_vals.items())},
        "gross_pozitif": len(gross_pos),
        "gross_pozitif_net_negatif": sum(
            1 for c in closes
            if (_num(c.get("gross_pct")) or 0.0) > 0
            and (_num(c.get("net_pct")) or 0.0) <= 0
        ),
        "gross_pozitif_ama_cost_icinde": len(within_cost),
        "gross_pozitif_ama_cost_icinde_net_toplam": _r(
            sum(_num(c.get("net_pct")) or 0.0 for c in within_cost), 6),
        "gross_cost_ustu": len(over_cost),
        "gross_cost_ustu_net_toplam": _r(
            sum(_num(c.get("net_pct")) or 0.0 for c in over_cost), 6),
        "gross_nonpozitif": len(closes) - len(gross_pos),
        "gross_nonpozitif_net_toplam": _r(
            sum(_num(c.get("net_pct")) or 0.0 for c in closes if (_num(c.get("gross_pct")) or 0.0) <= 0), 6),
        "net_pozitif_kalan": len(net_pos),
        "net_pozitif_toplam": _r(sum(_num(c.get("net_pct")) or 0.0 for c in net_pos), 6),
        "net_nonpozitif": len(net_nonpos),
        "net_nonpozitif_toplam": _r(sum(_num(c.get("net_pct")) or 0.0 for c in net_nonpos), 6),
        "reason_cost": {
            g["reason"]: _r(g["cost_toplam"], 4) for g in group_out
        },
    }

    # --- Süre dağılımı
    def _dur_stats(pairs_sub: list[dict[str, Any]]) -> dict[str, Any]:
        ds = [p["duration_sec"] for p in pairs_sub]
        if not ds:
            return {"n": 0, "min": None, "medyan": None, "ort": None, "max": None}
        return {
            "n": len(ds),
            "min": round(min(ds), 1),
            "medyan": round(statistics.median(ds), 1),
            "ort": round(sum(ds) / len(ds), 1),
            "max": round(max(ds), 1),
        }
    out["sure"] = {
        "genel": _dur_stats(pairs),
        "reason": {
            g["reason"]: _dur_stats([p for p in pairs if str(p["close"].get("reason") or "bilinmiyor") == g["reason"]])
            for g in group_out
        },
    }

    # --- Giriş özellikleri (yalnız gerçekten kayıtlı alanlar)
    prob_rows = [(p, _num(p["open"].get("probability"))) for p in pairs]
    prob_filled = [(p, v) for p, v in prob_rows if v is not None]
    prob_missing = [p for p, v in prob_rows if v is None]
    prob_vals = [v for _, v in prob_filled if v is not None]
    wins = [p for p in pairs if (_num(p["close"].get("net_pct")) or 0.0) > 0]
    losses = [p for p in pairs if (_num(p["close"].get("net_pct")) or 0.0) <= 0]

    def _prob_ozet(subset: list[dict[str, Any]]) -> dict[str, Any]:
        vals = [_num(p["open"].get("probability")) for p in subset]
        vals = [v for v in vals if v is not None]
        return {
            "n": len(vals),
            "ort": _r(sum(vals) / len(vals) if vals else None, 4),
            "medyan": _r(statistics.median(vals) if vals else None, 4),
        }

    bins = [(0.0, 0.55), (0.55, 0.60), (0.60, 0.65), (0.65, 0.70),
            (0.70, 0.80), (0.80, 0.90), (0.90, 1.01)]
    prob_bins = []
    for lo, hi in bins:
        rows = [p for p, v in prob_filled if lo <= float(v) < hi]
        st = _boot_stats([p["close"] for p in rows])
        st["aralik"] = f"{lo:.2f}-{hi:.2f}"
        prob_bins.append(st)

    hour_rows = collections.defaultdict(list)
    for p in pairs:
        h = _hour_local(p["open"].get("ts"))
        if h is not None:
            hour_rows[(h // 4) * 4].append(p)
    hours = []
    for h in sorted(hour_rows):
        st = _boot_stats([p["close"] for p in hour_rows[h]])
        st["aralik"] = f"{h:02d}-{h + 3:02d}"
        hours.append(st)

    sym_rows = collections.defaultdict(list)
    for p in pairs:
        sym_rows[p["symbol"]].append(p)
    symbols = []
    for sym, rows in sorted(sym_rows.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:10]:
        st = _boot_stats([p["close"] for p in rows])
        st["sembol"] = sym
        symbols.append(st)

    out["giris"] = {
        "probability_dolu": len(prob_filled),
        "probability_eksik": len(prob_missing),
        "probability_ort": _r(sum(prob_vals) / len(prob_vals) if prob_vals else None, 4),
        "probability_medyan": _r(statistics.median(prob_vals) if prob_vals else None, 4),
        "kazanan": _prob_ozet(wins),
        "kaybeden": _prob_ozet(losses),
        "probability_araliklari": prob_bins,
        "saat_UTC3_4saatlik": hours,
        "sembol_top10": symbols,
        "eksik_giris_ozellikleri": list(FEATURE_FIELDS),
        "eksik_not": "ledger AL kayıtlarında RSI, ATR yüzdesi, spread, volatilite rejimi alanları yok — veri yok",
    }

    # --- P0-59 yeni ledger alanları: doluluk + kazanan/kaybeden ortalamaları
    def _alan_doluluk_yeni(rows: list[dict[str, Any]], alanlar: tuple[str, ...]) -> dict[str, Any]:
        out_a: dict[str, Any] = {}
        for field in alanlar:
            vals = [r.get(field) for r in rows if r.get(field) is not None and r.get(field) != ""]
            out_a[field] = {"dolu": len(vals), "eksik": len(rows) - len(vals),
                            "toplam": len(rows), "veri_var": bool(vals)}
        return out_a

    def _sayisal_ozet_yeni(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
        vals = []
        for r in rows:
            v = _num(r.get(field))
            if v is not None:
                vals.append(v)
        return {"n": len(vals),
                "ort": _r(sum(vals) / len(vals) if vals else None, 4)}

    def _kategori_ozet_yeni(rows: list[dict[str, Any]], field: str) -> dict[str, Any]:
        vals = [str(r.get(field)) for r in rows
                if r.get(field) is not None and r.get(field) != ""]
        return {"n": len(vals),
                "degerler": dict(collections.Counter(vals).most_common(8))}

    acik_rows = opens
    kapali_rows = closes
    yeni_al: dict[str, Any] = {}
    for field, d in _alan_doluluk_yeni(acik_rows, FEATURE_FIELDS).items():
        if field in ("edge_turu", "rejim"):
            d["degerler"] = _kategori_ozet_yeni(acik_rows, field)["degerler"]
        else:
            d["kazanan"] = _sayisal_ozet_yeni([p["open"] for p in wins], field)
            d["kaybeden"] = _sayisal_ozet_yeni([p["open"] for p in losses], field)
            d["ort"] = _sayisal_ozet_yeni(acik_rows, field)["ort"]
        yeni_al[field] = d
    yeni_sat: dict[str, Any] = {}
    for field, d in _alan_doluluk_yeni(kapali_rows, KAPANIS_ALANLARI).items():
        if field in ("mfe_ts", "mae_ts"):
            # Zaman damgalarının ortalaması anlamlı değil; sadece doluluk.
            yeni_sat[field] = d
            continue
        d["kazanan"] = _sayisal_ozet_yeni([p["close"] for p in wins], field)
        d["kaybeden"] = _sayisal_ozet_yeni([p["close"] for p in losses], field)
        d["ort"] = _sayisal_ozet_yeni(kapali_rows, field)["ort"]
        yeni_sat[field] = d
    out["yeni_alanlar"] = {
        "giris": yeni_al,
        "kapanis": yeni_sat,
        "not": "Alan boşsa değer None/veri yok sayılır; sıfır varsayılmaz.",
    }
    eksikler = [f for f in FEATURE_FIELDS if not yeni_al[f]["veri_var"]]
    out["giris"]["eksik_giris_ozellikleri"] = eksikler
    out["giris"]["eksik_not"] = (
        "yukarıdaki alanlar ledger'da yok — veri yok" if eksikler
        else "tüm yeni giriş alanları dolu"
    )

    # --- State <-> ledger mutabakati
    state: dict[str, Any] = {}
    state_exists = False
    if state_path:
        try:
            loaded = json.loads(Path(state_path).read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                state = loaded
                state_exists = True
        except (OSError, ValueError, json.JSONDecodeError):
            state = {}
    ledger_net = sum(_num(c.get("net_pct")) or 0.0 for c in closes)
    dca_net = sum(_num(c.get("net_pct")) or 0.0 for c in closes
                  if str(c.get("reason") or "").startswith("dca:"))
    rec: dict[str, Any] = {
        "state_var": state_exists,
        "ledger_SAT": len(closes),
        "dca_SAT_net_toplam": _r(dca_net, 4),
        "ledger_net_toplam": _r(ledger_net, 6),
    }
    if state_exists:
        closed = _num(state.get("closed"))
        net_cum = _num(state.get("net_pct_cum"))
        rec.update({
            "state_closed": int(closed) if closed is not None else None,
            "closed_fark_ledger_eksi_state": (len(closes) - int(closed)) if closed is not None else None,
            "state_net_pct_cum": _r(net_cum, 6),
            "net_fark_ledger_eksi_state": _r(ledger_net - net_cum, 6) if net_cum is not None else None,
        })
    else:
        rec["not"] = "state veri yok"
    out["mutabakat"] = rec
    return out


def _fmt(value: Any) -> str:
    if value is None:
        return "veri yok"
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".") if value == value else "veri yok"
    return str(value)


def render_text(result: dict[str, Any]) -> str:
    L: list[str] = []
    if result.get("veri_yok"):
        return f"P0-56 strateji teşhisi — veri yok: {result.get('veri_yok')}"
    env = result["envanter"]
    L.append("P0-56 STRATEJİ TEŞHİSİ (SALT OKUMA)")
    L.append(f"Kaynak: {result['kaynak']['ledger']} | bozuk satır: {result['kaynak']['bozuk_satir']}")
    L.append("")
    L.append("1) VERİ ENVANTERİ")
    L.append(f"Kayıt: {env['kayit']['toplam']} (AL {env['kayit']['AL']}, SAT {env['kayit']['SAT']}, diğer {env['kayit']['diger']})")
    for field, sides in env["alanlar"].items():
        if field in ("hash", "prev_hash"):
            continue
        al = sides["AL"]
        sat = sides["SAT"]
        L.append(f"  {field}: AL {al['dolu']}/{al['toplam']} dolu, SAT {sat['dolu']}/{sat['toplam']} dolu")
    es = result["eslestirme"]
    L.append(f"FIFO eşleştirme: {es['eslesen']} eşleşen, {es['eslesmeyen_SAT']} eşleşmeyen SAT, {es['acik_AL']} açık AL {es['acik_AL_sembol']}")
    mut = result["mutabakat"]
    L.append(f"State: closed={_fmt(mut.get('state_closed'))} (ledger SAT {mut['ledger_SAT']}, fark {_fmt(mut.get('closed_fark_ledger_eksi_state'))}); "
             f"state net={_fmt(mut.get('state_net_pct_cum'))} ledger net={_fmt(mut.get('ledger_net_toplam'))} fark={_fmt(mut.get('net_fark_ledger_eksi_state'))}; "
             f"DCA SAT net={_fmt(mut.get('dca_SAT_net_toplam'))}")
    L.append("")
    top = result["toplam"]
    L.append("2) TOPLAM VE GİRİŞ KALİTESİ")
    L.append(f"SAT n={top['n']} gross_top={top['gross_toplam']} cost_top={top['cost_toplam']} net_top={top['net_toplam']} "
             f"net_ort={top['net_ort']} gross_ort={top['gross_ort']} kazanan={top['kazanan_net_pozitif']} kaybeden={top['kaybeden_net_negatif']}")
    for g in result["gruplar"]:
        L.append(f"  {g['reason']}: n={g['n']} net_top={g['net_toplam']} net_ort={g['net_ort']} gross_ort={g['gross_ort']} "
                 f"kazanan={g['kazanan_net_pozitif']} mfe_dolu={g['mfe_dolu']} mfe_pozitif={g['mfe_pozitif']}")
    m = result["mfe"]
    L.append(f"MFE: dolu {m['mfe_dolu']}/{m['kapanis_toplam']} (eksik {m['mfe_eksik']}); mfe>0 {m['mfe_pozitif']}; "
             f"mfe>0 & net<0 {m['mfe_gt_0_net_negatif']}; mfe>0 & net<=0 {m['mfe_gt_0_net_nonpozitif']}; "
             f"mfe>cost & net<0 {m['mfe_gt_cost_net_negatif']}; mfe ort={_fmt(m['mfe_ort'])} medyan={_fmt(m['mfe_medyan'])}")
    L.append(f"MFE süresi: {m['mfe_suresi']}")
    t = result["izleyen_stop"]
    L.append(f"izleyen_stop: n={t['n']} net_top={t['net_toplam']} gross_top={t['gross_toplam']} cost_top={t['cost_toplam']} "
             f"kazanan={t['kazanan']} mfe_dolu={t['mfe_dolu']} mfe_pos={t['mfe_pozitif']} "
             f"mfe-gross ort={_fmt(t['mfe_eksi_cikis_ort'])} medyan={_fmt(t['mfe_eksi_cikis_medyan'])} "
             f"min={_fmt(t['mfe_eksi_cikis_min'])} max={_fmt(t['mfe_eksi_cikis_max'])}")
    giris = result["giris"]
    L.append(f"Giriş probability: dolu {giris['probability_dolu']}, eksik {giris['probability_eksik']}, ort={_fmt(giris['probability_ort'])} medyan={_fmt(giris['probability_medyan'])}; "
             f"kazanan ort={_fmt(giris['kazanan']['ort'])} (n={giris['kazanan']['n']}), kaybeden ort={_fmt(giris['kaybeden']['ort'])} (n={giris['kaybeden']['n']})")
    for st in giris["probability_araliklari"]:
        L.append(f"  prob {st['aralik']}: n={st['n']} net_top={st['net_toplam']} net_ort={st['net_ort']} kazanan={st['kazanan_net_pozitif']}")
    for st in giris["saat_UTC3_4saatlik"]:
        L.append(f"  saat {st['aralik']}: n={st['n']} net_top={st['net_toplam']} net_ort={st['net_ort']} kazanan={st['kazanan_net_pozitif']}")
    L.append(f"Eksik giriş özellikleri: {', '.join(giris['eksik_giris_ozellikleri'])} — {giris['eksik_not']}")
    L.append("")
    L.append("YENİ ALANLAR (P0-59)")
    yeni = result.get("yeni_alanlar") or {}
    for baslik, blok in (("AL giriş", yeni.get("giris") or {}),
                         ("SAT kapanış", yeni.get("kapanis") or {})):
        for field, d in blok.items():
            if not d.get("veri_var"):
                L.append(f"  {baslik} {field}: veri yok (0/{d.get('toplam', 0)} dolu)")
                continue
            satir = f"  {baslik} {field}: {d.get('dolu')}/{d.get('toplam')} dolu"
            if "kazanan" in d:
                satir += (f" | kazanan ort={_fmt(d['kazanan']['ort'])} (n={d['kazanan']['n']})"
                          f" | kaybeden ort={_fmt(d['kaybeden']['ort'])} (n={d['kaybeden']['n']})")
            if "degerler" in d:
                satir += f" | değerler={d['degerler']}"
            L.append(satir)
    L.append("")
    L.append("3) MALİYET DAĞILIMI")
    c = result["maliyet"]
    L.append(f"cost_top={c['cost_toplam']} ort={c['cost_ortalama']} değerler={c['cost_degerleri']}")
    L.append(f"gross>0: {c['gross_pozitif']} (net<=0: {c['gross_pozitif_net_negatif']}); "
             f"0<gross<=cost: {c['gross_pozitif_ama_cost_icinde']} net_top={c['gross_pozitif_ama_cost_icinde_net_toplam']}; "
             f"gross>cost: {c['gross_cost_ustu']} net_top={c['gross_cost_ustu_net_toplam']}; "
             f"gross<=0: {c['gross_nonpozitif']} net_top={c['gross_nonpozitif_net_toplam']}")
    L.append(f"net>0 kalan: {c['net_pozitif_kalan']} net_top={c['net_pozitif_toplam']}; net<=0: {c['net_nonpozitif']} net_top={c['net_nonpozitif_toplam']}")
    L.append(f"reason maliyet: {c['reason_cost']}")
    L.append("")
    L.append("SÜRELER (sn)")
    for reason, d in result["sure"]["reason"].items():
        L.append(f"  {reason}: n={d['n']} medyan={_fmt(d['medyan'])} ort={_fmt(d['ort'])} min={_fmt(d['min'])} max={_fmt(d['max'])}")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P0-56 olasılık motoru salt okuma teşhisi")
    parser.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    parser.add_argument("--state", default=str(DEFAULT_STATE))
    parser.add_argument("--json", action="store_true", help="JSON çıktı")
    args = parser.parse_args(argv)
    result = analyze(args.ledger, args.state)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
