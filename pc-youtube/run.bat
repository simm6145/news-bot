@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 yt_summary.py %* >> log.txt 2>&1) || (python yt_summary.py %* >> log.txt 2>&1)
