# API uçları ve yetki gereksinimleri

Otomatik üretildi: `python scripts/api_listesi.py`. Kaynak: `backend/app/main.py`.

Yetki mimarisi: yerel ağ istekleri serbesttir; **uzaktan** (X-Forwarded-For)
istekler `X-HSC-Token` ister. Aşağıdaki `herkese açık` liste tek istisnadır
(`_UZAK_SERBEST = ['/health', '/auth/login', '/auth/verify', '/apk']`). `/mobile/*` ayrıca oturum + rol +
`config.yaml mobile_actions` bayrağı ister (varsayılan KAPALI → 403).

| Sınıf | Uç sayısı |
|---|---|
| WS: uzaktan token | 2 |
| herkese açık | 4 |
| mobil: X-HSC-Token + rol | 4 |
| uzaktan token (yerel ağ serbest) | 138 |

| Metot | Yol | Yetki |
|---|---|---|
| GET | `/` | uzaktan token (yerel ağ serbest) |
| GET | `/action/feedback` | uzaktan token (yerel ağ serbest) |
| GET | `/alarms` | uzaktan token (yerel ağ serbest) |
| POST | `/alarms` | uzaktan token (yerel ağ serbest) |
| GET | `/alarms/active` | uzaktan token (yerel ağ serbest) |
| GET | `/alarms/triggered` | uzaktan token (yerel ağ serbest) |
| DELETE | `/alarms/{alarm_id}` | uzaktan token (yerel ağ serbest) |
| POST | `/alarms/{alarm_id}/reset` | uzaktan token (yerel ağ serbest) |
| POST | `/alarms/{alarm_id}/toggle` | uzaktan token (yerel ağ serbest) |
| GET | `/alerts/scheduler-status` | uzaktan token (yerel ağ serbest) |
| GET | `/apk` | herkese açık |
| GET | `/app/version` | uzaktan token (yerel ağ serbest) |
| GET | `/archive/status` | uzaktan token (yerel ağ serbest) |
| GET | `/audit_report` | uzaktan token (yerel ağ serbest) |
| POST | `/auth/login` | herkese açık |
| GET | `/auth/verify` | herkese açık |
| GET | `/bist/quote/{symbol}` | uzaktan token (yerel ağ serbest) |
| GET | `/bot/audit` | uzaktan token (yerel ağ serbest) |
| GET | `/btc/assistant` | uzaktan token (yerel ağ serbest) |
| GET | `/budget_panel` | uzaktan token (yerel ağ serbest) |
| GET | `/changes` | uzaktan token (yerel ağ serbest) |
| GET | `/chart/data` | uzaktan token (yerel ağ serbest) |
| POST | `/chart/symbol` | uzaktan token (yerel ağ serbest) |
| POST | `/chart/timeframe` | uzaktan token (yerel ağ serbest) |
| POST | `/copy/paper` | uzaktan token (yerel ağ serbest) |
| GET | `/data/freshness/check` | uzaktan token (yerel ağ serbest) |
| GET | `/data/freshness/policy` | uzaktan token (yerel ağ serbest) |
| GET | `/data_reliability` | uzaktan token (yerel ağ serbest) |
| GET | `/decisions` | uzaktan token (yerel ağ serbest) |
| GET | `/deploy/checklist` | uzaktan token (yerel ağ serbest) |
| POST | `/device/command` | uzaktan token (yerel ağ serbest) |
| GET | `/digest` | uzaktan token (yerel ağ serbest) |
| GET | `/docs` | uzaktan token (yerel ağ serbest) |
| GET | `/docs/oauth2-redirect` | uzaktan token (yerel ağ serbest) |
| GET | `/evidence-archive` | uzaktan token (yerel ağ serbest) |
| POST | `/evidence-archive/build` | uzaktan token (yerel ağ serbest) |
| GET | `/evidence-chain` | uzaktan token (yerel ağ serbest) |
| POST | `/evidence-chain/report` | uzaktan token (yerel ağ serbest) |
| GET | `/evidence/suggest` | uzaktan token (yerel ağ serbest) |
| GET | `/evidence_suggest` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-config` | uzaktan token (yerel ağ serbest) |
| POST | `/experiment-config` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-config/load` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-config/nearest` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-log` | uzaktan token (yerel ağ serbest) |
| POST | `/experiment-log` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-log/audit` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment-plan` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment_log` | uzaktan token (yerel ağ serbest) |
| POST | `/experiment_log` | uzaktan token (yerel ağ serbest) |
| GET | `/experiment_plan` | uzaktan token (yerel ağ serbest) |
| GET | `/export` | uzaktan token (yerel ağ serbest) |
| GET | `/freshness` | uzaktan token (yerel ağ serbest) |
| GET | `/gate/alerts` | uzaktan token (yerel ağ serbest) |
| GET | `/gate/status` | uzaktan token (yerel ağ serbest) |
| GET | `/global/fetch` | uzaktan token (yerel ağ serbest) |
| GET | `/global/markets` | uzaktan token (yerel ağ serbest) |
| GET | `/global/validate` | uzaktan token (yerel ağ serbest) |
| GET | `/go-gap` | uzaktan token (yerel ağ serbest) |
| GET | `/go_gap` | uzaktan token (yerel ağ serbest) |
| GET | `/health` | herkese açık |
| GET | `/health/panel` | uzaktan token (yerel ağ serbest) |
| GET | `/health/resilient` | uzaktan token (yerel ağ serbest) |
| GET | `/history` | uzaktan token (yerel ağ serbest) |
| GET | `/install/bridge` | uzaktan token (yerel ağ serbest) |
| GET | `/install/download` | uzaktan token (yerel ağ serbest) |
| POST | `/install/download` | uzaktan token (yerel ağ serbest) |
| GET | `/install/file/{key}` | uzaktan token (yerel ağ serbest) |
| POST | `/install/link` | uzaktan token (yerel ağ serbest) |
| GET | `/install/manifest` | uzaktan token (yerel ağ serbest) |
| GET | `/install/status` | uzaktan token (yerel ağ serbest) |
| GET | `/install/verify` | uzaktan token (yerel ağ serbest) |
| POST | `/install_bridge` | uzaktan token (yerel ağ serbest) |
| GET | `/install_bridge/status` | uzaktan token (yerel ağ serbest) |
| GET | `/journal` | uzaktan token (yerel ağ serbest) |
| POST | `/mcp` | uzaktan token (yerel ağ serbest) |
| GET | `/metrics` | uzaktan token (yerel ağ serbest) |
| POST | `/mobile/actions/kill-switch` | mobil: X-HSC-Token + rol |
| GET | `/mobile/onaylar` | mobil: X-HSC-Token + rol |
| POST | `/mobile/onaylar/{pid}/onayla` | mobil: X-HSC-Token + rol |
| POST | `/mobile/onaylar/{pid}/reddet` | mobil: X-HSC-Token + rol |
| POST | `/mobile_auth/login` | uzaktan token (yerel ağ serbest) |
| POST | `/mobile_auth/logout` | uzaktan token (yerel ağ serbest) |
| POST | `/mobile_auth/verify` | uzaktan token (yerel ağ serbest) |
| GET | `/openapi.json` | uzaktan token (yerel ağ serbest) |
| GET | `/order/rehearsal` | uzaktan token (yerel ağ serbest) |
| GET | `/orders/open` | uzaktan token (yerel ağ serbest) |
| GET | `/orders/query/{order_id}` | uzaktan token (yerel ağ serbest) |
| GET | `/overview` | uzaktan token (yerel ağ serbest) |
| GET | `/param_versions` | uzaktan token (yerel ağ serbest) |
| POST | `/param_versions/rollback` | uzaktan token (yerel ağ serbest) |
| POST | `/params/rollback/{version}` | uzaktan token (yerel ağ serbest) |
| POST | `/params/snapshot` | uzaktan token (yerel ağ serbest) |
| GET | `/params/versions` | uzaktan token (yerel ağ serbest) |
| GET | `/perf` | uzaktan token (yerel ağ serbest) |
| GET | `/performance/panel` | uzaktan token (yerel ağ serbest) |
| GET | `/pnl` | uzaktan token (yerel ağ serbest) |
| GET | `/portfolio` | uzaktan token (yerel ağ serbest) |
| POST | `/portfolio/refresh` | uzaktan token (yerel ağ serbest) |
| GET | `/price/check` | uzaktan token (yerel ağ serbest) |
| GET | `/privacy` | uzaktan token (yerel ağ serbest) |
| POST | `/push/register` | uzaktan token (yerel ağ serbest) |
| POST | `/push/send` | uzaktan token (yerel ağ serbest) |
| GET | `/push/status` | uzaktan token (yerel ağ serbest) |
| GET | `/redoc` | uzaktan token (yerel ağ serbest) |
| GET | `/regressions` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/data` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/pause` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/play` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/seek` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/speed` | uzaktan token (yerel ağ serbest) |
| GET | `/replay/status` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/step` | uzaktan token (yerel ağ serbest) |
| POST | `/replay/stop` | uzaktan token (yerel ağ serbest) |
| GET | `/report` | uzaktan token (yerel ağ serbest) |
| GET | `/report/modules` | uzaktan token (yerel ağ serbest) |
| GET | `/report/text` | uzaktan token (yerel ağ serbest) |
| GET | `/report_copy` | uzaktan token (yerel ağ serbest) |
| GET | `/risk` | uzaktan token (yerel ağ serbest) |
| GET | `/setup-code` | uzaktan token (yerel ağ serbest) |
| POST | `/signal/follow` | uzaktan token (yerel ağ serbest) |
| GET | `/signal/market` | uzaktan token (yerel ağ serbest) |
| POST | `/signal/publish` | uzaktan token (yerel ağ serbest) |
| POST | `/signal/subscribe` | uzaktan token (yerel ağ serbest) |
| GET | `/state` | uzaktan token (yerel ağ serbest) |
| POST | `/strategies` | uzaktan token (yerel ağ serbest) |
| GET | `/strategies/{strategy_id}` | uzaktan token (yerel ağ serbest) |
| POST | `/strategies/{strategy_id}/code` | uzaktan token (yerel ağ serbest) |
| GET | `/suggestions` | uzaktan token (yerel ağ serbest) |
| GET | `/suggestions/v2` | uzaktan token (yerel ağ serbest) |
| GET | `/suggestions_v2` | uzaktan token (yerel ağ serbest) |
| GET | `/sync` | uzaktan token (yerel ağ serbest) |
| GET | `/tax/lots` | uzaktan token (yerel ağ serbest) |
| GET | `/terms` | uzaktan token (yerel ağ serbest) |
| GET | `/timeframes` | uzaktan token (yerel ağ serbest) |
| GET | `/trades` | uzaktan token (yerel ağ serbest) |
| GET | `/triggers` | uzaktan token (yerel ağ serbest) |
| POST | `/triggers` | uzaktan token (yerel ağ serbest) |
| DELETE | `/triggers/{kural_id}` | uzaktan token (yerel ağ serbest) |
| POST | `/tv/webhook` | uzaktan token (yerel ağ serbest) |
| GET | `/varliklar` | uzaktan token (yerel ağ serbest) |
| GET | `/watchlist` | uzaktan token (yerel ağ serbest) |
| POST | `/watchlist/alert` | uzaktan token (yerel ağ serbest) |
| GET | `/watchlist/export` | uzaktan token (yerel ağ serbest) |
| GET | `/watchlist/history` | uzaktan token (yerel ağ serbest) |
| GET | `/weekly` | uzaktan token (yerel ağ serbest) |
| WS | `/ws` | WS: uzaktan token |
| WS | `/ws/seq` | WS: uzaktan token |

Toplam: **148** uç.
Gerçek emir yetkisi bu listeden BAĞIMSIZ olarak `ui/order_gate.py` kapısındadır; hiçbir uç `allow_real_orders` açamaz.
