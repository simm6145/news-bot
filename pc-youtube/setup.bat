@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] Installing programs...
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -m pip install -q -r requirements.txt
if errorlevel 1 (echo Python not found or install failed. & pause & exit /b 1)
if not exist config.txt (echo config.txt is missing. Copy config_example.txt to config.txt and fill it in. & pause & exit /b 1)
echo [2/3] Test run (check the Telegram news room)...
%PY% yt_summary.py --test
echo [3/3] Registering schedule: every day 06:30-12:00, every 10 min
schtasks /create /f /tn "NewsBotYoutube" /tr "\"%~dp0run.bat\"" /sc daily /st 06:30 /ri 10 /du 05:30
echo.
echo Done. Results are written to log.txt in this folder.
pause
