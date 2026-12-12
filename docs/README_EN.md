# HSC Borsa Analiz — English Quick Start

HSC Borsa Analiz is a **paper-only** market analysis terminal for Borsa İstanbul
(BIST) and crypto. It provides technical analysis, portfolio tracking, risk
management and evidence-based decision support.

> **This is not investment advice.** Crypto assets are highly volatile and you
> can lose all of your capital. Real-order authority is **closed by default
> (NO-GO)** and can only activate after measured evidence thresholds and a
> human authorization step. Every screen is read-only with respect to real
> orders unless that gate passes.

## Requirements

- Windows 10/11 (the primary target), Python 3.11+
- Optional: Flutter SDK for the Android app (`app/`)
- No exchange API key is needed for paper mode or market data.

## Install and run

```powershell
# from the repository root
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# start the backend + panel (local ports)
.\.venv\Scripts\python launch_all.py

# or only the Streamlit panel
.\.venv\Scripts\streamlit run streamlit_app.py
```

The panel opens locally. Remote access over the internet requires a tunnel
and a session token; see `docs/` for the Turkish deployment notes.

## Tests

```powershell
# Python test suite
.\.venv\Scripts\python -m pytest tests -q

# Flutter app (if the SDK is installed)
cd app
flutter test
```

## Safety model (short)

- Order gate: fail-closed, evidence thresholds + human arm key; default NO-GO.
- Kill switch / daily loss cap / drawdown brakes are always on.
- Secrets never enter git; API keys live in the local encrypted vault.
- Webhook alerts only record signals; they never create order authority.
- Paper ledger is hash-chained and auditable.

## Languages

The panel and the mobile app support Turkish, English, German and Arabic
(RTL on mobile). Translations live in `locales/` (panel) and
`app/lib/l10n/*.arb` (Flutter).

## Legal

Terms of use, privacy (KVKK/GDPR) and the risk disclosure are in
[`docs/YASAL_METINLER.md`](YASAL_METINLER.md) (Turkish and English drafts).
Store preparation notes are in [`docs/MAGAZA_HAZIRLIK.md`](MAGAZA_HAZIRLIK.md).

## Project layout

| Path | What it is |
|---|---|
| `streamlit_app.py`, `app_pages/` | Streamlit panel (48 pages) |
| `backend/` | FastAPI backend |
| `ui/` | Trading, risk, analysis and safety modules |
| `app/` | Flutter Android app |
| `tests/` | Python test suite |
| `docs/` | Legal, store and operations documents |
| `ORTAK_CALISMA/` | Shared task queue / agent collaboration protocol |
