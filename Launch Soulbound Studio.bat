@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 soulbound_studio.py & pause & exit /b)
python soulbound_studio.py
pause
