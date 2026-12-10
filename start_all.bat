@echo off
rem ESKİ coklu baslatici — DEPRECATED. Artik TEK baslatici launch_all.py vardir.
rem Eski davranis watchdog_runner + autonomous_scheduler + tr_runner'i ayri ayri
rem baslatirdi. Bunu yapmayin: duplikate surec ve kilit sorunlarina yol aciyordu.
rem Bu dosya yalnizca uyumluluk icin tek baslaticiya yonlendirir. Gercek emir
rem yollari ui/order_gate.py + config.yaml security.allow_real_orders:false ile kapalidir.
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" exit /b 1
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0launch_all.py"
exit /b 0
