# Bağımlılık envanteri

Kaynak: `requirements*.txt` ve `app/pubspec.yaml` (salt okuma).

## Zafiyet taraması

Tarama yapılamadı: bu turda çevrimdışı kural geçerli (ağ çağrısı yok, paket kurulmadı).
İnternet olan ortamda: `pip-audit -r requirements.txt` ve `flutter pub outdated`.

## requirements.txt

- `fastapi>=0.109.0`
- `uvicorn[standard]>=0.27.0`
- `sqlalchemy[asyncio]>=2.0.0`
- `alembic>=1.13.0`
- `pydantic-settings>=2.0.0`
- `greenlet>=3.0.0`
- `aiohttp>=3.9.0`
- `aiosqlite>=0.19.0`
- `yfinance>=0.2.48`
- `pandas>=2.2.0`
- `numpy>=1.24.0`
- `matplotlib>=3.7.0`
- `pyyaml>=6.0`
- `python-dotenv>=1.0.0`
- `requests>=2.31.0`
- `streamlit>=1.57.0`
- `altair>=5.0.0`
- `borsapy==0.6.0`
- `croniter>=2.0.0`
- `tomli>=2.0.0; python_version < "3.11"`
- `jsonschema>=4.20.0`
- `psutil>=5.9`
- `segno>=1.6.0`
- `cryptography>=42.0`
- `babel>=2.14`
- `tzdata>=2024.1; platform_system == "Windows"`

## requirements-dev.txt

- `-r requirements.txt`
- `pytest>=8`
- `pytest-asyncio>=0.23`
- `pytest-xdist>=3`
- `ruff>=0.5`

## requirements.lock.txt

- `altair==6.3.0`
- `annotated-doc==0.0.7`
- `annotated-types==0.8.0`
- `anyio==4.16.0`
- `attrs==26.1.0`
- `beautifulsoup4==4.15.0`
- `borsapy==0.6.0`
- `certifi==2026.10.23`
- `cffi==2.1.1`
- `charset-normalizer==3.5.2`
- `click==8.5.1`
- `contourpy==1.4.0`
- `croniter==7.0.0`
- `cryptography==51.0.1`
- `curl-cffi==0.17.0`
- `cycler==0.12.1`
- `et-xmlfile==2.0.0`
- `fastapi==0.165.1`
- `fonttools==4.68.0`
- `h11==0.16.0`
- `httpcore==1.0.9`
- `httptools==0.9.0`
- `httpx==0.28.1`
- `idna==3.20`
- `itsdangerous==2.2.0`
- `jinja2==3.1.6`
- `jsonschema==4.26.0`
- `jsonschema-specifications==2025.9.1`
- `kiwisolver==1.5.1`
- `lxml==6.1.3`
- `markupsafe==3.0.4`
- `matplotlib==3.11.2`
- `narwhals==2.29.0`
- `numpy==2.5.5`
- `openpyxl==3.1.5`
- `opentelemetry-api==1.45.3`
- `packaging==26.3`
- `pandas==3.1.1`
- `peewee==4.5.3`
- `pillow==13.0.0`
- `platformdirs==4.14.7`
- `protobuf==7.36.2`
- `psutil==7.2.2`
- `pyarrow==26.0.1`
- `pycparser==3.12`
- `pydantic==2.14.3`
- `pydantic-core==2.50.4`
- `pydantic-settings==2.16.4`
- `pydeck==0.9.3`
- `pyparsing==3.3.3`
- `python-dateutil==4.0.0`
- `python-dotenv==1.2.4`
- `python-multipart==0.0.34`
- `pytz==2026.6`
- `pyyaml==6.0.3`
- `referencing==0.37.0`
- `requests==2.34.2`
- `rpds-py==2026.9.1`
- `segno==1.6.6`
- `soupsieve==4.1.1`
- `starlette==1.10.0`
- `streamlit==1.67.0`
- `typing-extensions==4.16.0`
- `typing-inspection==0.4.5`
- `tzdata==2026.6`
- `urllib3==2.8.0`
- `uvicorn==0.54.0`
- `watchdog==7.1.0`
- `watchfiles==1.3.0`
- `websocket-client==1.9.2`
- `websockets==17.4`
- `yfinance==1.8.0`

## app/pubspec.yaml

- `sdk` flutter
- `flutter_localizations` 
- `sdk` flutter
- `flutter_riverpod` ^2.6.0
- `web_socket_channel` ^3.0.0
- `fl_chart` ^0.65.0
- `webview_flutter` ^4.14.1
- `firebase_messaging` ^15.1.0
- `firebase_core` ^3.6.0
- `shared_preferences` ^2.3.2
- `local_auth` ^2.3.0
- `connectivity_plus` ^6.1.0
- `permission_handler` ^11.3.1
- `share_plus` ^10.0.0
- `url_launcher` ^6.3.0
- `package_info_plus` ^8.0.2
- `device_info_plus` ^11.1.0
- `flutter_local_notifications` ^18.0.1
- `hive` ^2.2.3
- `hive_flutter` ^1.1.0
- `path_provider` ^2.1.4
- `crypto` ^3.0.5
- `app_links` ^6.4.1
- `intl` ^0.20.0
