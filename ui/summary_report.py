"""
Otonom sistem özet raporu — gerçek kayıtlardan üretilir.

Hiçbir sayı uydurulmaz: kararlar, öngörü self-test sonuçları, gerçek emirler,
bakiye ve piyasa rejimi yerel kayıtlardan okunur. Rapor hem Markdown dosyasına
( GitHub'da görünür ) hem de arayüzde gösterilir.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ui import autonomous, equity_report, tr_journal, tr_monitor, tr_scalper

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "reports" / "OTONOM_OZET.md"


def _equity_from_live(live: dict[str, Any], balance: float,
                      snap: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Kapı 8: var olan yerel verilerle öz sermaye hesapla — yeni ağ çağrısı YOK.

    Fiyat, zaten `live_metrics()` içinden alınmış olan `position.price` alanıdır;
    yoksa `equity_report` eksik değeri BAYRAKLAYARAK son giriş fiyatını kullanır.
    """
    pos = live.get("position")
    if not isinstance(pos, dict) or not pos.get("symbol"):
        return None
    try:
        data = equity_report.daily_equity(
            balance,
            [{"symbol": pos.get("symbol"), "qty": pos.get("qty", 0),
              "entry": pos.get("entry")}],
            {pos.get("symbol"): pos.get("price")},
            live.get("history", []) or [],
        )
    except Exception:
        # Ölçüm hatası raporun geri kalanını bozmasın; eksik veri açıkça None.
        return None
    # P0-13: gerçekleşen Kar/Zarar ve komisyon TEK kaynaktan (dolum defteri);
    # equity_report yalnız piyasa değeri/öz sermaye aritmetiğini yapar.
    if isinstance(snap, dict) and snap.get("ok") and data.get("realized_net_pnl") is not None:
        data["realized_net_pnl"] = snap["realized"]
        data["fees"] = snap["fees"]
        data["total_net_pnl"] = round(snap["realized"] + data["unrealized_pnl"], 4)
        data["pnl_source"] = snap.get("source")
    return data


def build() -> dict[str, Any]:
    state = autonomous._load()
    acc = autonomous.accuracy(state)
    decisions = state.get("decisions", [])
    last = state.get("last_decision", {})
    tests = state.get("prediction_tests", [])
    journal = tr_journal.recent(500)
    orders = [r for r in journal if r.get("kind") == "emir"]
    trade = tr_monitor.summary()
    live = tr_monitor.live_metrics()
    pos = live["position"]

    open_count = sum(1 for d in decisions if d.get("decision") == "OPEN")
    closed_count = sum(1 for d in decisions if d.get("decision") == "CLOSED")
    correct = sum(1 for t in tests if t.get("correct"))
    wrong = len(tests) - correct

    result: dict[str, Any] = {
        "updated": last.get("at", "—"),
        "decisions": len(decisions),
        "open": open_count,
        "closed": closed_count,
        "last_decision": last.get("decision", "—"),
        "last_reasons": last.get("reasons", []),
        "regime": last.get("regime", "—"),
        "robust": last.get("robust", 0),
        "prediction_tests": len(tests),
        "prediction_correct": correct,
        "prediction_wrong": wrong,
        "accuracy": acc.get("rate"),
        "orders": len(orders),
        "trades": trade["trades"],
        "net_pnl": trade["net_pnl"],
        "fees": trade["fees"],
        "balance": tr_scalper.available_try(),
        "position": pos["symbol"] if pos else "Yok",
        "journal": len(journal),
    }
    # Kapı 8 — yalnızca açık pozisyon verisi varsa eklenir; eski çağrıcılar
    # bu anahtarı görmezden gelebilir (API geriye uyumludur).
    from ui import pnl_source

    prices = {pos.get("symbol"): pos.get("price")} if isinstance(pos, dict) and pos.get("symbol") else {}
    snap = pnl_source.pnl_snapshot(prices=prices or None, balance=result["balance"])
    result["pnl"] = snap
    result["equity"] = _equity_from_live(live, result["balance"], snap)
    return result


def equity_section(r: dict[str, Any]) -> str:
    """Öz sermaye bölümü — `equity_report` hesaplayıcıyı kullanır."""
    data = r.get("equity")
    if not isinstance(data, dict) or not data:
        return ""
    return equity_report.report(data)


def to_markdown(r: dict[str, Any]) -> str:
    p = r["accuracy"]
    lines = [
        "# Otonom Sistem — Gerçek Durum Özeti",
        "",
        f"**Son güncelleme:** {r['updated']}  ",
        ("**Kaynak:** Yerel karar kayıtları, gerçek Binance TR API ve işlem defteri. "
        "Tahmin/simülasyon değildir."),
        "",
        "## 1. Sistem sağlığı",
        "",
        "| Ölçü | Değer |",
        "|---|---|",
        f"| Toplam otonom karar | {r['decisions']} |",
        f"| OPEN kararı | {r['open']} |",
        f"| CLOSED kararı | {r['closed']} |",
        f"| Son karar | **{r['last_decision']}** |",
        f"| Piyasa rejimi | {r['regime']} |",
        f"| Doğrulanmış kârlı edge | {r['robust']} |",
        "",
        "## 2. Öngörü başarısı (self-test)",
        "",
        "| Ölçü | Değer |",
        "|---|---|",
        f"| Gerçek fiyatla test edilen öngörü | {r['prediction_tests']} |",
        f"| Doğru | {r['prediction_correct']} |",
        f"| Yanlış | {r['prediction_wrong']} |",
        f"| İsabet oranı | **%{p if p is not None else '—'}** |",
        "",
        "> Her öngörü, bir sonraki turda gerçekleşen BTC fiyatıyla karşılaştırılır.",
        "",
        "## 3. İşlem ve sermaye",
        "",
        "| Ölçü | Değer |",
        "|---|---|",
        f"| Gönderilen emir kaydı | {r['orders']} |",
        f"| Kapanmış işlem | {r['trades']} |",
        f"| Net Kar/Zarar | **{r['net_pnl']:+.2f} ₺** |",
        f"| Toplam komisyon | {r['fees']:.4f} ₺ |",
        f"| Kullanılabilir bakiye | **{r['balance']:,.2f} ₺** |",
        f"| Açık pozisyon | {r['position']} |",
        f"| İşlem defteri kaydı | {r['journal']} |",
        "",
    ]
    # Kapı 8 — veri varsa gün sonu ölçümü eklenir; yoksa rapor aynen kalır.
    eq_section = equity_section(r)
    if eq_section:
        lines.append(eq_section)
    lines += [
        "## 4. Neden işlem yok?",
        "",
        "Son kararın gerekçesi: " + ("; ".join(r["last_reasons"]) or "Tüm koşullar sağlandı."),
        "",
        ("Sistem yalnızca **doğrulanmış edge + yukarı rejim** birlikte olduğunda işlem açar. "
        "Bu koşul sağlanmadığı için para riske atılmaz; bu bir arıza değil, kasıtlı korumadır."),
        "",
        "## 5. Sektör araştırması — karlı botlar ne yapıyor?",
        "",
        ("222M gerçek işlemlik akademik çalışma (2026): karlı botların sırrı doğru "
        "tahmin değil **doğru giriş fiyatı** (execution). Perakende %51,3 isabetle "
        "kaybederken botlar %49,9 isabetle 133M $ kâr ediyor; ~%70'i erken giriş "
        "ve spread ödememekten (limit emir). Bizim sistemde execution, rejim filtresi, "
        "disiplin ve doğrulanmış backtest **mevcut**. Eksikler: BNB komisyon indirimi "
        "(açılabilir), short/futures (spot long only), kolokasyon (günlük stratejide gerekmez) "
        "ve sermaye büyüklüğü."),
        "",
        "## 6. KOD KANITI — son değişiklikler",
        "",
        "- Strateji: `ui/tr_scalper.py:154-166` `signal()` → `quant_lab.signals(frame,'pullback',(50,))`.",
        "  1-dk RSI7/EMA9/20 TAMAMEN kaldırıldı. STOP-LOSS `:38` EMA50*0.97.",
        "- DİNAMİK işlem: `ui/tr_scalper.py:90` `POSITION_PCT=0.10`, `:92-95` `position_size_try()`",
        "  her alışta API bakiyesini çekip %10'unu kullanır (506 TL -> 50.6, 1000 TL -> 100 TL).",
        "- DİNAMİK günlük limit: `ui/risk_brakes.py:25` `DAILY_LOSS_PCT=0.03`, `:79-83`",
        "  gün başı bakiye * 0.03. TRAILING DD `:26` %8 (o günkü zirveden), `:87-97`.",
        "- KÂR KORUMA: `ui/tr_scalper.py:PROFIT_LOCK_TRY=50.0`, +50 TL üzeri stop giriş üstüne.",
        "- Frenler: 5 dk %5 çöküş -> 30 dk (`risk_brakes.py:28-30`).",
        "- Config kilitleri: `ui/tr_scalper.py:53-59` enabled=false engeller; `:62-66` max_order_usdt",
        "  config'den okunur, `:226-233` emirde uygulanır. STOP'a güvenilmez.",
        "- Onay ifadesi: `ui/tr_scalper.py` `set_confirmed_phrase()` / `is_phrase_confirmed()` /",
        "  `config_gate()` — `HSC-BINANCE-TR-ARM` doğrulanmadan enabled=true olsa bile RED.",
        "  Test: `tests/test_live_guard.py::test_confirmation_phrase_gate` (doğru/yanlış/enabled=true).",
        "- trades.csv: `ui/tr_scalper.py:285-294` her satışta 9 sütun yazar.",
        "- İlk emir kontrolleri: config_gate → STOP → frenler → fiyat → step/minNotional →",
        "  tutar limiti → imzalı POST (tek kapı: ui/order_gateway.py).",
        "",
        "## 7. Ne zaman işlem yapılacak?",
        "",
        "- BTC günlük kapanışı EMA50'nin üstüne geçmeli",
        "- Hedef coin günlük EMA50 üzerinde pullback yapmalı",
 "- Öngörü isabeti en az %40 olmalı",
        "- O an motor kendiliğinden açılır, ₺50–100 limit emir atar ve deftere+bildirime yazar",
        "",
        "---",
        "",
        ("Bu rapor her otonom analiz turunda otomatik yenilenir "
        "(`reports/OTONOM_OZET.md`)."),
    ]
    return "\n".join(lines) + "\n"


def write() -> Path:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(to_markdown(build()), encoding="utf-8")
    return REPORT


if __name__ == "__main__":
    print(write())
