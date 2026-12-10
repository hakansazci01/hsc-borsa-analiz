@echo off
rem HSC Mini HUD - masaustunde her zaman ustte, saydam, tasinabilir canli durum.
rem Emir gondermez; yalnizca okur (salt goruntu).
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" exit /b 0
start "" /B ".venv\Scripts\pythonw.exe" -m ui.mini_hud
exit /b 0
