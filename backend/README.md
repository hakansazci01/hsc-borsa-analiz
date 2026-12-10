# HSC Borsa Analiz - Windows Backend

Paper trading terminal backend for the Flutter mobile/Windows application.

## 🎯 Overview

This backend provides:
- **REST API** (port 8010) - All endpoints expected by the Flutter mobile app
- **WebSocket** (`/ws/seq`) - Real-time bidirectional communication with sequence tracking
- **Data Feeds** - BIST (TEFAS), Crypto (Binance), Forex (TwelveData)
- **Signal Engine** - Multi-strategy evaluation (trend follow, mean reversion, breakout)
- **Portfolio Management** - Paper trading with commissions, K/Z tracking
- **Risk Metrics** - Drawdown, volatility, concentration (HHI)
- **Walk-Forward Optimization** - DSR, PBO, OOS expectancy
- **Experiment/Evidence System** - Paper-only evidence logging, GO/NO-GO gap analysis
- **Install Bridge** - Windows↔Mobile secure pairing via one-time tokens
- **Mobile Auth** - Token-based authentication for full UI access

## 📋 Endpoints (matching Flutter app expectations)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/health/panel` | GET | Health panel data |
| `/decisions` | GET | Decision audit trail |
| `/history` | GET | Run history points |
| `/suggestions` | GET | Parameter suggestions |
| `/changes` | GET | Change notifications |
| `/portfolio` | GET | Paper portfolio |
| `/portfolio/refresh` | POST | Refresh with real data |
| `/varliklar` | GET | Real assets (TRY) |
| `/export` | GET | CSV export |
| `/risk` | GET | Risk metrics |
| `/weekly` | GET | Weekly summary |
| `/param_versions` | GET | Parameter versions |
| `/param_versions/rollback` | POST | Rollback params |
| `/regressions` | GET | Regression alerts |
| `/perf` | GET | Performance metrics |
| `/freshness` | GET | Data freshness |
| `/journal` | GET | Decision journal |
| `/audit_report` | GET | Audit report |
| `/report_copy` | GET | Report copy (text) |
| `/timeframes` | GET | Multi-timeframe analysis |
| `/suggestions_v2` | GET | Combined suggestions |
| `/overview` | GET | System overview |
| `/digest` | GET | Daily digest |
| `/go_gap` | GET | GO/NO-GO gap analysis |
| `/experiment_plan` | GET | Experiment plan summary |
| `/experiment_log` | GET | Evidence log |
| `/experiment_log` | POST | Submit evidence |
| `/evidence_suggest` | GET | Suggest evidence fields |
| `/install_bridge` | POST | Create install token |
| `/install_bridge/status` | GET | Install bridge status |
| `/budget_panel` | GET | Performance budget |
| `/global/markets` | GET | Global markets (read-only) |
| `/data_reliability` | GET | Data reliability metrics |
| `/mobile_auth/login` | POST | Mobile login |
| `/mobile_auth/verify` | POST | Verify token |
| `/mobile_auth/logout` | POST | Logout |
| `/ws/seq` | WS | WebSocket (seq/ack/broadcast) |

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Windows 10/11

### Installation

```cmd
cd backend
start.bat install
```

Or PowerShell:
```powershell
.\start.ps1 -Install
```

### Configuration

1. Copy `.env.example` to `.env`:
```cmd
copy .env.example .env
```

2. Edit `.env` with your API keys:
```env
TWELVE_DATA_API_KEY=your_key_here
ALPHAVANTAGE_API_KEY=your_key_here
MOBILE_AUTH_PASSWORD=your_secure_password
```

3. (Optional) Customize `config.local.yaml` for local overrides

### Run

**Production:**
```cmd
start.bat
```

**Development (auto-reload):**
```cmd
start.bat dev
```

PowerShell:
```powershell
.\start.ps1          # Production
.\start.ps1 -Dev     # Development
```

### Verify

Open browser:
- **API Docs**: http://localhost:8010/docs
- **Health**: http://localhost:8010/health
- **WebSocket**: ws://localhost:8010/ws/seq?device=mobil

## 🔧 Windows Firewall

Allow port 8010 for mobile access:
```powershell
New-NetFirewallRule -DisplayName "HSC 8010" -Direction Inbound -LocalPort 8010 -Protocol TCP -Action Allow
```

## 📱 Mobile App Connection

1. Mobile and PC on same Wi-Fi
2. Get PC LAN IP: `ipconfig` → IPv4 (e.g., `192.168.1.42`)
3. In mobile app: Settings → `192.168.1.42:8010` → "Test et ve başlat"
4. Login with credentials from `.env`

## 🏗 Architecture

```
backend/
├── app/
│   ├── main.py              # FastAPI app + all endpoints
│   ├── core/
│   │   ├── config.py        # Config management (YAML + env)
│   │   └── database.py      # SQLAlchemy + aiosqlite models
│   ├── services/
│   │   ├── data_feeds.py    # BIST/Crypto/Forex feeds
│   │   ├── signal_engine.py # Multi-strategy evaluation
│   │   ├── portfolio.py     # Paper trading portfolio
│   │   ├── optimization.py  # Walk-forward DSR/PBO/OOS
│   │   ├── experiment.py    # Evidence + GO/NO-GO
│   │   └── install_bridge.py# Mobile pairing + auth
│   └── ws/
│       └── manager.py       # WebSocket seq/ack/broadcast
├── config.yaml              # Main configuration
├── config.local.yaml        # Local overrides (gitignored)
├── requirements.txt         # Python dependencies
├── start.bat / start.ps1    # Windows startup scripts
└── .env.example            # Environment template
```

## 🔐 Security Notes

- **NO-GO Enforcement**: All endpoints return `verdict: "NO-GO"`, `live_allowed: false`
- **Paper Only**: Zero real orders, zero fund movement
- **Fail-Closed**: Network errors return safe defaults (null/empty)
- **Sequence Integrity**: WebSocket uses monotonic seq, exactly-once semantics
- **Tokens**: Install bridge tokens are single-use, time-limited (5 min default)
- **Mobile Auth**: Session tokens with expiry, failed attempt lockout

## 📊 Key Features

### Data Feeds
- **TEFAS**: Turkish fund prices (BIST proxies)
- **Binance**: Real-time crypto via WebSocket + REST fallback
- **TwelveData**: Forex prices (requires API key)

### Signal Engine
- **Trend Follow**: EMA crossover + RSI filter
- **Mean Reversion**: Bollinger Bands + RSI
- **Breakout**: Donchian channels + volume confirmation
- **Evaluation**: Every 30s (configurable)

### Portfolio
- **Paper Trading**: Maker/taker fees, position sizing, risk limits
- **TRY Denominated**: Nakit, varlık, açık/gerçekleşen K/Z
- **HODL Comparison**: Benchmark against buy & hold

### Optimization
- **Walk-Forward**: Train 252d / Test 63d / Step 21d
- **Metrics**: DSR (Deflated Sharpe), PBO (Prob of Backtest Overfitting), OOS Expectancy
- **Auto-Save**: Best params versioned with rollback capability

### Experiments
- **Evidence Only**: No auto-execution, manual verification required
- **GO/NO-GO Gate**: Multi-criteria (DSR, PBO, OOS, trades, drawdown)
- **Gap Analysis**: Shows which criteria unmet, what evidence needed

## 🐛 Troubleshooting

### Mobile can't connect
- Check Windows Firewall (port 8010)
- Verify same Wi-Fi network
- Use LAN IP (not 127.0.0.1)
- Check `netstat -an | findstr 8010`

### No data in mobile app
- Check data feeds running: logs should show "stored X ticks"
- Verify API keys in `.env`
- Check `/health/panel` for decision count

### WebSocket disconnects
- Sequence gap: mobile will auto-reconnect and catch-up
- Check `manager.get_connected_devices()` in logs

### Database locked
- Only one backend instance at a time
- Delete `hsc.db-wal` / `hsc.db-shm` if stale

## 📝 Logs

- Console: Structured JSON logs
- File: `logs/hsc.log` (daily rotation, 30-day retention)
- Level: Set via `LOG_LEVEL` in `.env` or `config.yaml`

## 🔄 Development

```bash
# Run tests
python -m pytest tests/ -v

# Format code
python -m black app/
python -m isort app/

# Type check
python -m mypy app/
```

## 📄 License

MIT - Part of HSC Borsa Analiz project