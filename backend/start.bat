@echo off
chcp 65001 >nul
echo === HSC Borsa Analiz Backend ===

REM Check Python
where python >nul 2>&1
if errorlevel 1 (
    where python3 >nul 2>&1
    if errorlevel 1 (
        echo ERROR: Python not found. Please install Python 3.10+
        pause
        exit /b 1
    ) else (
        set PYTHON=python3
    )
) else (
    set PYTHON=python
)

for /f "tokens=*" %%i in ('%PYTHON% --version') do echo Using %%i

REM Install dependencies if requested
if "%1"=="install" (
    echo Installing dependencies...
    %PYTHON% -m pip install --upgrade pip
    %PYTHON% -m pip install -r requirements.txt
    echo Dependencies installed!
)

REM Check config
if not exist config.yaml (
    echo ERROR: config.yaml not found!
    pause
    exit /b 1
)

if not exist config.local.yaml (
    echo Creating .env from example...
    copy .env.example .env 2>nul
    echo Please edit .env with your API keys
)

REM Initialize database
echo Initializing database...
%PYTHON% -c "import asyncio; from app.core.database import init_db; asyncio.run(init_db())"
echo Database ready!

REM Start server
echo Starting server on http://0.0.0.0:8010
echo WebSocket: ws://0.0.0.0:8010/ws/seq
echo API Docs: http://localhost:8010/docs
echo.
echo Press Ctrl+C to stop
echo.

if "%1"=="dev" (
    %PYTHON% -m uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload --log-level info
) else (
    %PYTHON% -m uvicorn app.main:app --host 0.0.0.0 --port 8010 --log-level info
)