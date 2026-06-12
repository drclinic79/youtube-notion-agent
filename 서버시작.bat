@echo off
title YouTube Notion Agent
cd /d "%~dp0"
echo.
echo  YouTube Notion Agent
echo  http://localhost:8000
echo.
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
pause
