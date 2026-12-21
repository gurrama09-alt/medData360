@echo off
title MedData360 Unified Server (DO NOT CLOSE)
cd /d "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Python virtual environment not found at "%~dp0backend\.venv"
    pause
    exit /b 1
)

if not exist "..\frontend\out\index.html" (
    echo ERROR: Frontend build not found at "%~dp0frontend\out\index.html"
    pause
    exit /b 1
)

echo ========================================================
echo   Starting MedData360 on http://127.0.0.1:8000
echo   Keep this window OPEN while using the app!
echo ========================================================
echo.

".venv\Scripts\python.exe" -u -m uvicorn app.main:app --host 127.0.0.1 --port 8000

echo.
echo MedData360 server stopped.
pause
