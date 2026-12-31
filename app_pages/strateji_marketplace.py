"""Strategy Marketplace - Kullanıcı stratejilerini paylaş ve yukle."""
from __future__ import annotations
from ui import i18n
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
STRATEGIES_DIR = ROOT / "users" / "strategies"
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_SAFE_FILE = re.compile(r"^[A-Za-z0-9_-]{1,64}\.json$")


def _safe_path(filename: str) -> Path | None:
    """STRATEGIES_DIR içinde kalacak güvenli .json yolu; uygunsuzsa None."""
    name = str(filename or "")
    if not _SAFE_FILE.match(name):
        return None
    base = STRATEGIES_DIR.resolve()
    path = (base / name).resolve()
    try:
        path.relative_to(base)
    except ValueError:
        return None
    return path

# Stratégı schema validation
def validate_strategy(strategy: dict) -> tuple[bool, str]:
    """Strateji JSON şema validation."""
    required_top_level = ["id", "name", "symbols", "timeframe", "performance"]
    for key in required_top_level:
        if key not in strategy:
            return False, f"Missing required key: {key}"
    perf = strategy.get("performance", {})
    perf_keys = ["total_trades", "winning_trades", "losing_trades"]
    for key in perf_keys:
        if key not in perf:
            return False, f"Missing performance key: {key}"
    if not isinstance(strategy["id"], str) or not _SAFE_ID.match(strategy["id"]):
        return False, "id must be safe string ([A-Za-z0-9_-], max 64)"
    if not isinstance(strategy["name"], str):
        return False, "name must be string"
    if not isinstance(strategy["symbols"], list) or len(strategy["symbols"]) == 0:
        return False, "symbols must be non-empty list"
    return True, ""


def generate_strategy_id() -> str:
    """Unique strategy ID generatörü."""
    import uuid
    return f"strat_{uuid.uuid4().hex[:8]}"


def save_strategy(strategy: dict, filepath: str) -> bool:
    """Stratejiyi JSON dosyasına kaydet."""
    try:
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(strategy, f, indent=2, default=lambda o: float(o) if isinstance(o, float) else o)
        return True
    except Exception as e:
        st.error(f"Kaydetme hatası: {e}")
        return False


def load_strategy(filepath: str) -> dict:
    """JSON dosyasından strateji yükle."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        st.error(f"Yükleme hatası: {e}")
        return {}


def list_strategies() -> list:
    """Kullanıcı stratejiler listesini getir."""
    if not STRATEGIES_DIR.is_dir():
        STRATEGIES_DIR.mkdir(parents=True, exist_ok=True)
    return sorted([f.name for f in STRATEGIES_DIR.glob("*.json")])


def delete_strategy(filename: str) -> bool:
    """Stratejiyi sil."""
    try:
        filepath = _safe_path(filename)
        if filepath is None:
            return False
        filepath.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def example_usage():
    """Strategy Marketplace demo."""
    st.title(i18n.m("Strategy Marketplace"))
    
    # Left column: Yeni strateji oluştur
    with st.expander(i18n.m("Yeni Strateji Oluştur"), expanded=True):
        strat_id = st.text_input(i18n.m("Strateji ID"), value="strat_001")
        strat_name = st.text_input(i18n.m("Strateji Adı"))
        strat_desc = st.text_area(i18n.m("Açıklama"))
        strat_author = st.text_input(i18n.m("Yazar"))
        
        col1, col2 = st.columns(2)
        with col1:
            paper_only = st.checkbox(i18n.m("Sadece Paper Trading"), value=True)
        with col2:
            version = st.selectbox(i18n.m("Sürüm"), ["1.0.0", "1.1.0", "2.0.0"])
        
        st.caption(i18n.m("Traded Sembollers:"))
        symbols = st.multiselect(
            i18n.m("Semboller"),
            ["BTC_TRY", "ETH_TRY", "BNB_TRY", "THYAO.IS", "SAAB.IS"],
            default=["BTC_TRY"]
        )
        
        st.caption(i18n.m("Strateji Zaman Dilimi:"))
        timeframe = st.selectbox(i18n.m("Zaman Dilimi"), ["1m", "3m", "5m", "15m", "1h", "4h", "1d"], index=3)
        
        st.caption(i18n.m("Sipariş Parametreleri:"))
        order_side = st.selectbox(i18n.m("Yön"), ["BUY", "SELL"])
        order_type = st.selectbox(i18n.m("Emir Türü"), ["MARKET", "LIMIT", "STOP_LOSS"])
        qty = st.number_input("Miktar", min_value=0.0, value=0.001, format="%.6f")
        price = st.number_input(i18n.m("Fiyat (LIMIT için)"), min_value=0.0, value=0.0, format="%.2f")
        
        st.caption(i18n.m("Risk ve Performans Eşikleri:"))
        max_drawdown = st.slider(i18n.m("Maks Drawdown %"), 0, 50, 5)
        win_rate_target = st.slider(i18n.m("Win Rate %"), 0, 100, 55)
        expectancy_target = st.number_input("Expectancy", min_value=0.0, value=0.5, format="%.2f")
        
        st.caption(i18n.m("Strategy Parameters:"))
        parameters = st.text_area(i18n.m("Parametreler (JSON)"), height=150)
        
        if st.button(i18n.m("Stratejiyi Kaydet"), type="primary"):
            strategy = {
                "id": strat_id,
                "name": strat_name or "Unknown",
                "description": strat_desc or "",
                "author": strat_author or "Anonymous",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "version": version,
                "paper_only": paper_only,
                "symbols": symbols,
                "timeframe": timeframe,
                "order_side": order_side,
                "order_type": order_type,
                "qty": qty,
                "price": price,
                "max_drawdown": max_drawdown,
                "win_rate_target": win_rate_target,
                "expectancy_target": expectancy_target,
                "parameters": {},
                "performance": {
                    "total_trades": 0,
                    "winning_trades": 0,
                    "losing_trades": 0,
                    "total_profit": 0.0,
                    "total_loss": 0.0,
                    "net_profit": 0.0,
                    "win_rate": 0.0,
                    "expectancy": 0.0,
                    "max_drawdown": 0.0,
                    "sharpe_ratio": 0.0,
                }
            }
            
            is_valid, msg = validate_strategy(strategy)
            if not is_valid:
                st.error(msg)
            else:
                filepath = _safe_path(f"{strat_id}.json")
                if filepath is None:
                    st.error(i18n.m("Geçersiz strateji ID"))
                elif save_strategy(strategy, str(filepath)):
                    st.success(i18n.m("Strateji başarıyla kaydedildi!"))
                    st.rerun()
    
    # Right column: Kaydedilen stratejiler
    st.divider()
    st.subheader(i18n.m("Kaydedilen Stratejiler"))
    
    strategies = list_strategies()
    
    if not strategies:
        st.info(i18n.m("Henüz kaydedilmiş strateji yok."))
    else:
        st.caption(i18n.m("Toplam: {} strateji").format(len(strategies)))
        
        for filename in strategies:
            filepath = STRATEGIES_DIR / filename
            strategy = load_strategy(filepath)
            
            with st.expander("{} - {}".format(strategy.get("name", "Bilinmiyor"), strategy.get("id", "Bilinmiyor"))):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.write(i18n.m("Adı:"), strategy.get("name", i18n.m("Bilinmiyor")))
                    st.write(i18n.m("Yazar:"), strategy.get("author", i18n.m("Bilinmiyor")))
                    st.write(i18n.m("Semboller:"), strategy.get("symbols", []))
                    st.write(i18n.m("Zaman Dilimi:"), strategy.get("timeframe", i18n.m("Bilinmiyor")))
                    st.write(i18n.m("Sürüm:"), strategy.get("version", i18n.m("Bilinmiyor")))
                    st.write(i18n.m("Paper Only:"), i18n.m("Evet") if strategy.get("paper_only") else i18n.m("Hayır"))
                    st.write(i18n.m("Toplam İşlem:"), strategy.get("performance", {}).get("total_trades", 0))
                
                with col2:
                    if st.button(i18n.m("Yükle"), key="load_{}".format(filename)):
                        st.session_state["loaded_strategy"] = strategy
                        st.success(i18n.m("Strateji yüklendi!"))
                        st.rerun()
                    
                    if st.button("Sil", key="del_{}".format(filename), type="secondary"):
                        if delete_strategy(filename):
                            st.success(i18n.m("Strateji silindi!"))
                            st.rerun()


# Streamlit sayfaları çalıştırırken sayfa gövdesi doğrudan yürütülür.
example_usage()