<#
.SYNOPSIS
    HSC Borsa Analiz Backend - Windows Startup Script
.DESCRIPTION
    Starts the FastAPI backend server with all services
#>

param(
    [switch]$Install,
    [switch]$Dev
)

Write-Host "=== HSC Borsa Analiz Backend ===" -ForegroundColor Cyan

# Check Python
$python = "python"
if (!(Get-Command $python -ErrorAction SilentlyContinue)) {
    $python = "python3"
}
if (!(Get-Command $python -ErrorAction SilentlyContinue)) {
    Write-Error "Python not found. Please install Python 3.10+"
    exit 1
}

$version = & $python --version
Write-Host "Using $version" -ForegroundColor Green

# Check/Install dependencies
if ($Install) {
    Write-Host "Installing dependencies..." -ForegroundColor Yellow
    & $python -m pip install --upgrade pip
    & $python -m pip install -r requirements.txt
    Write-Host "Dependencies installed!" -ForegroundColor Green
}

# Check config
$configPath = "config.yaml"
$localConfigPath = "config.local.yaml"

if (!(Test-Path $configPath)) {
    Write-Error "config.yaml not found!"
    exit 1
}

if (!(Test-Path $localConfigPath)) {
    Write-Host "Creating config.local.yaml from example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env" -ErrorAction SilentlyContinue
    Write-Host "Please edit .env with your API keys" -ForegroundColor Yellow
}

# Initialize database
Write-Host "Initializing database..." -ForegroundColor Yellow
& $python -c "import asyncio; from app.core.database import init_db; asyncio.run(init_db())"
Write-Host "Database ready!" -ForegroundColor Green

# Start server
Write-Host "Starting server on http://0.0.0.0:8010" -ForegroundColor Cyan
Write-Host "WebSocket: ws://0.0.0.0:8010/ws/seq" -ForegroundColor Cyan
Write-Host "API Docs: http://localhost:8010/docs" -ForegroundColor Cyan
Write-Host "" -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop" -ForegroundColor Gray

if ($Dev) {
    & $python -m uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload --log-level info
} else {
    & $python -m uvicorn app.main:app --host 0.0.0.0 --port 8010 --log-level info
}