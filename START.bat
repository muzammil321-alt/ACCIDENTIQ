@echo off
title ACCIDENTIQ
cd /d %~dp0
echo ============================================
echo  ACCIDENTIQ - US Accident Severity Prediction
echo ============================================
echo Checking port 8000...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
  echo Killing old server on port 8000, PID %%a
  taskkill /PID %%a /F >nul 2>&1
)
if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
echo Installing requirements (first run takes a few minutes)...
pip install -r requirements.txt
echo Starting ACCIDENTIQ at http://127.0.0.1:8000
start http://127.0.0.1:8000
python run.py
pause
