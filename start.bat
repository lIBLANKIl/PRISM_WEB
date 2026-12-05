@echo off
rem PRISM: start web + model server on this PC, then open the browser.
cd /d "%~dp0"
if exist start.local.bat call start.local.bat

if not defined PRISM_PYTHON (
  echo [PRISM] Copy start.local.example.bat to start.local.bat and set PRISM_PYTHON.
  pause
  exit /b 1
)
if not exist server\models.json (
  echo [PRISM] Copy server\models.example.json to server\models.json and fill in the model paths.
  pause
  exit /b 1
)

"%PRISM_PYTHON%" -m pip install -q -r server\requirements.txt
cd server
start "" cmd /c "timeout /t 5 >nul & start http://localhost:8000"
"%PRISM_PYTHON%" -m uvicorn app:app --host 127.0.0.1 --port 8000
